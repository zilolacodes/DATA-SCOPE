"""
Data-Scope Dataset Profiling & Statistical Analysis Module
Preserves source dataframe integrity while calculating summary metrics,
column quality breakdowns, numeric statistics, and category aggregations.

Numeric Profiling Reliability Rules:
1. Ignore empty cells (None, NaN, "") and space-only whitespace cells ("   ") per Data-Scope taxonomy.
2. A column is judged numeric if >= 95% of remaining valid cells parse as numbers.
3. The count of skipped non-numeric cells is tracked and exposed so nothing is hidden.
4. Decimal separators ('.' or ',') are handled inside statistical conversion only, never mutating displayed data.
5. Histograms use a discrete 1-bar-per-value axis for <= 30 unique integer values; otherwise continuous bins = min(40, ceil(sqrt(n))).
"""

import math
from typing import Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd

from .parsing import (
    is_space_only_string,
    is_ordinary_empty,
    count_missing_cells,
    predicate_mask,
    is_missing_cell,
    count_predicate,
)


def get_dataset_overview_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculate the 5 primary overview metrics for Single Dataset Explorer."""
    missing_counts = count_missing_cells(df)
    total_duplicates = int(df.duplicated().sum())

    return {
        "total_rows": len(df),
        "total_cols": len(df.columns),
        "empty_nan_cells": missing_counts["empty_nan"],
        "space_only_cells": missing_counts["space_only"],
        "duplicate_rows": total_duplicates,
        "total_missing_cells": missing_counts["total_missing"],
    }


def parse_numeric_series(
    series: pd.Series,
    decimal_separator: str = "."
) -> Tuple[pd.Series, int]:
    """
    Parse a series of raw string cells into numeric floats without mutating source data.

    Evaluation Rules:
    - Empty cells (None, NaN, "") and space-only cells ("   ") are ignored.
    - If decimal_separator is ',', converts '1,5' to 1.5 strictly within the calculation.
    - Raw strings in series remain untouched.
    - Returns (valid_numeric_series, skipped_non_numeric_count).
    """
    valid_mask = ~predicate_mask(series, is_ordinary_empty) & ~predicate_mask(series, is_space_only_string)
    valid_vals = series[valid_mask]
    if len(valid_vals) == 0:
        return pd.Series(dtype=float), 0

    # Parse each distinct value once, then map back to the rows (same result, much faster
    # on large columns with repeated values).
    codes, uniques = pd.factorize(valid_vals, use_na_sentinel=False)
    u_str = pd.Series(uniques, dtype=object).astype(str)
    if decimal_separator == ",":
        u_str = u_str.str.replace(",", ".", regex=False)
    # Keep pd.to_numeric's own dtype (int64 when every value is a whole number) and the column name.
    parsed_u = pd.to_numeric(u_str, errors="coerce").to_numpy()
    numeric_parsed = pd.Series(parsed_u[codes], index=valid_vals.index, name=series.name)
    valid_numeric = numeric_parsed.dropna()
    skipped_count = int(len(valid_vals) - len(valid_numeric))
    return valid_numeric, skipped_count


def is_numeric_column(
    series: pd.Series,
    decimal_separator: str = "."
) -> Tuple[bool, int]:
    """
    Determine if a column is judged as numeric per Data-Scope reliability rule:
    - Ignore empty and space-only cells.
    - A column is numeric if >= 95% of remaining valid cells parse as numbers
      (taking decimal_separator '.' or ',' into account).
    - Returns (is_numeric: bool, skipped_non_numeric_count: int), ensuring
      the count of skipped non-numeric cells is exposed and nothing is hidden.
    """
    valid_mask = ~predicate_mask(series, is_ordinary_empty) & ~predicate_mask(series, is_space_only_string)
    valid_vals = series[valid_mask]
    total_valid = len(valid_vals)
    if total_valid == 0:
        return False, 0

    valid_numeric, skipped_count = parse_numeric_series(series, decimal_separator=decimal_separator)
    pct_numeric = len(valid_numeric) / total_valid
    return (pct_numeric >= 0.95), skipped_count


def infer_column_type(
    series: pd.Series,
    decimal_separator: str = "."
) -> str:
    """
    Infer semantic column type without coercing original series values.

    Evaluation Rule:
    1. Empty and space-only cells are ignored.
    2. If no valid cells remain, returns 'Empty'.
    3. A column is numeric if >= 95% of remaining cells parse as numbers:
       - If all successfully parsed numbers are integers, returns 'Integer'.
       - Otherwise, returns 'Decimal / Float'.
    4. If > 0% but < 95% of remaining cells parse as numbers, returns 'Mixed (Text / Numeric)'.
    5. If 0% parse as numbers, returns 'Text / Categorical'.
    """
    valid_mask = ~predicate_mask(series, is_ordinary_empty) & ~predicate_mask(series, is_space_only_string)
    valid_vals = series[valid_mask]
    total_valid = len(valid_vals)
    if total_valid == 0:
        return "Empty"

    valid_numeric, skipped_count = parse_numeric_series(series, decimal_separator=decimal_separator)
    valid_numeric_count = len(valid_numeric)

    if (valid_numeric_count / total_valid) >= 0.95:
        if (valid_numeric % 1 == 0).all():
            return "Integer"
        return "Decimal / Float"
    elif valid_numeric_count > 0:
        return "Mixed (Text / Numeric)"
    return "Text / Categorical"


def get_column_quality_profile(
    df: pd.DataFrame,
    decimal_separator: str = "."
) -> pd.DataFrame:
    """
    Generate detailed column-by-column data quality statistics.
    Includes count of skipped non-numeric cells for transparency.
    """
    records = []
    total_rows = len(df)

    for col in df.columns:
        series = df[col]
        # One pass per column: the same rules as infer_column_type / is_numeric_column,
        # without parsing the column three times.
        empty_mask = predicate_mask(series, is_ordinary_empty)
        space_mask = predicate_mask(series, is_space_only_string)
        total_valid = int((~empty_mask & ~space_mask).sum())
        if total_valid == 0:
            col_type, skipped_non_numeric = "Empty", 0
        else:
            valid_numeric, skipped_non_numeric = parse_numeric_series(series, decimal_separator=decimal_separator)
            share = len(valid_numeric) / total_valid
            if share >= 0.95:
                col_type = "Integer" if (valid_numeric % 1 == 0).all() else "Decimal / Float"
            elif len(valid_numeric) > 0:
                col_type = "Mixed (Text / Numeric)"
            else:
                col_type = "Text / Categorical"

        empty_count = int((series.isna() | (series == "")).astype(bool).sum())
        space_count = int(space_mask.sum())
        total_missing = empty_count + space_count

        empty_pct = (empty_count / total_rows * 100) if total_rows > 0 else 0.0
        space_pct = (space_count / total_rows * 100) if total_rows > 0 else 0.0
        total_missing_pct = (total_missing / total_rows * 100) if total_rows > 0 else 0.0

        records.append({
            "Column Name": col,
            "Data Type": col_type,
            "Empty / NaN Count": empty_count,
            "Empty / NaN %": f"{empty_pct:.1f}%",
            "Space-Only Count": space_count,
            "Space-Only %": f"{space_pct:.1f}%",
            "Total Missing": total_missing,
            "Total Missing %": f"{total_missing_pct:.1f}%",
            "Skipped Non-Numeric": skipped_non_numeric,
        })

    return pd.DataFrame(records)


def get_numeric_column_summary(
    df: pd.DataFrame,
    col_name: str,
    decimal_separator: str = "."
) -> Optional[Dict[str, Any]]:
    """
    Calculate descriptive statistics and IQR outlier thresholds for a numeric column.
    Does not mutate original dataframe.

    Parsing Rules:
    - Ignores empty and space-only cells.
    - With decimal_separator ',', converts '1,5' to 1.5 strictly inside stats calculation,
      leaving df raw cells untouched.
    - Tracks and returns 'skipped_non_numeric_count' so nothing is hidden.
    """
    if col_name not in df.columns:
        return None

    series = df[col_name]
    num_series, skipped_count = parse_numeric_series(series, decimal_separator=decimal_separator)

    if len(num_series) == 0:
        return None

    q25 = float(num_series.quantile(0.25))
    median_val = float(num_series.median())
    q75 = float(num_series.quantile(0.75))
    iqr = q75 - q25
    lower_bound = q25 - (1.5 * iqr)
    upper_bound = q75 + (1.5 * iqr)

    outliers = num_series[(num_series < lower_bound) | (num_series > upper_bound)]

    return {
        "column_name": col_name,
        "valid_count": int(len(num_series)),
        "mean": float(num_series.mean()),
        "std": float(num_series.std()) if len(num_series) > 1 else 0.0,
        "min": float(num_series.min()),
        "q25": q25,
        "median": median_val,
        "q75": q75,
        "max": float(num_series.max()),
        "iqr": iqr,
        "lower_bound": lower_bound,
        "upper_bound": upper_bound,
        "outlier_count": int(len(outliers)),
        "numeric_series": num_series,
        "skipped_non_numeric_count": skipped_count,
    }


def get_histogram_spec(series: pd.Series) -> Dict[str, Any]:
    """
    Determine histogram binning strategy per Data-Scope rules:
    - If the column has <= 30 unique integer values: use one bar per value (discrete axis).
    - Otherwise: use continuous binned axis with bins = min(40, ceil(sqrt(n))).

    Returns dict with keys:
    - 'mode': 'discrete' or 'binned'
    - 'is_integer': bool
    - 'unique_count': int
    - 'bins': int
    - 'n': int
    """
    num_series = pd.to_numeric(series, errors="coerce").dropna()
    n = len(num_series)
    if n == 0:
        return {
            "mode": "discrete",
            "is_integer": False,
            "unique_count": 0,
            "bins": 0,
            "n": 0,
        }

    finite = num_series[num_series.abs() < 2 ** 53]
    is_integer = bool(len(finite) == n and (num_series % 1 == 0).all())
    unique_count = int(num_series.nunique())

    if is_integer and unique_count <= 30:
        return {
            "mode": "discrete",
            "is_integer": True,
            "unique_count": unique_count,
            "bins": unique_count,
            "n": n,
        }
    else:
        bins = min(40, max(1, math.ceil(math.sqrt(n))))
        return {
            "mode": "binned",
            "is_integer": is_integer,
            "unique_count": unique_count,
            "bins": bins,
            "n": n,
        }


def get_categorical_summary(
    df: pd.DataFrame,
    category_col: str,
    numeric_col: Optional[str] = None,
    decimal_separator: str = "."
) -> pd.DataFrame:
    """
    Aggregate category counts or numeric sum using groupby.sum(min_count=1).
    Distinguishes empty / missing categories clearly.
    Respects custom decimal_separator during numeric summation.
    """
    if category_col not in df.columns:
        return pd.DataFrame()

    def unique_value_label(preferred: str) -> str:
        """
        Keep the aggregate column name distinct from the category column name.
        A dataset whose own column is literally named 'Record Count' (or
        'Sum of <metric>') otherwise produced two identically named columns,
        which crashes chart rendering with a duplicate-column error.
        """
        if preferred != category_col:
            return preferred
        candidate = f"{preferred} (aggregate)"
        suffix = 2
        while candidate == category_col:
            candidate = f"{preferred} (aggregate {suffix})"
            suffix += 1
        return candidate

    temp_df = pd.DataFrame()
    cat = df[category_col]
    missing = predicate_mask(cat, is_missing_cell).to_numpy()
    codes, uniques = pd.factorize(cat, use_na_sentinel=False)
    labels = np.array([str(u) for u in uniques], dtype=object)
    temp_df["Category"] = pd.Series(np.where(missing, "(Missing / Blank)", labels[codes]), index=cat.index,
                                    dtype=object)

    if numeric_col and numeric_col in df.columns:
        s = df[numeric_col]
        if decimal_separator == ",":
            s_str = s.astype(str).str.replace(",", ".", regex=False)
        else:
            s_str = s
        temp_df["MetricValue"] = pd.to_numeric(s_str, errors="coerce")
        # groupby.sum(min_count=1) preserves NaN when all values in group are NaN
        value_label = unique_value_label(f"Sum of {numeric_col}")
        grouped = temp_df.groupby("Category", as_index=False)["MetricValue"].sum(min_count=1)
        grouped.columns = [category_col, value_label]
        grouped = grouped.sort_values(by=value_label, ascending=False, na_position="last")
    else:
        value_label = unique_value_label("Record Count")
        grouped = temp_df["Category"].value_counts(dropna=False).reset_index()
        grouped.columns = [category_col, value_label]

    return grouped


def get_space_only_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Filter rows containing at least one space-only cell."""
    if df.empty:
        return df
    mask = df.map(is_space_only_string).astype(bool).any(axis=1)
    return df[mask]


def get_duplicate_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Filter all rows that participate in duplication, sorted for comparison."""
    mask = df.duplicated(keep=False)
    return df[mask].sort_values(by=list(df.columns))
