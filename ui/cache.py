"""
Data-Scope Caching Layer
Streamlit @st.cache_data wrappers for core computational functions.
Keeps core/ free of Streamlit imports while accelerating repeat interactions.
All cache keys use primitive arguments (file bytes, string delimiters/names) rather than UploadedFile objects.
"""

from typing import Optional, Dict, Any, Tuple
import pandas as pd
import streamlit as st

from core.parsing import parse_csv_file, ParseResult
from core.profiling import (
    get_dataset_overview_metrics,
    get_column_quality_profile,
    get_numeric_column_summary,
    get_categorical_summary,
    get_space_only_rows,
    get_duplicate_rows,
)
from core.comparison import (
    compare_dataset_structures,
    get_missing_values_comparison,
    validate_id_column,
    compare_records,
)


@st.cache_data(show_spinner="Reading file…", max_entries=8)
def load_csv(file_bytes: bytes, delimiter: str = ",", name: str = "dataset.csv") -> ParseResult:
    """Cached CSV parser wrapping core.parsing.parse_csv_file with strict bytes key."""
    return parse_csv_file(file_bytes, delimiter=delimiter, filename=name)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_dataset_overview_metrics(file_bytes: bytes, delimiter: str = ",", name: str = "dataset.csv") -> Dict[str, Any]:
    """Cached overview metrics calculation."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return {}
    return get_dataset_overview_metrics(res.df)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_column_quality_profile(
    file_bytes: bytes,
    delimiter: str = ",",
    decimal_separator: str = ".",
    name: str = "dataset.csv"
) -> pd.DataFrame:
    """Cached column-level quality profiling with decimal separator support."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return pd.DataFrame()
    return get_column_quality_profile(res.df, decimal_separator=decimal_separator)


@st.cache_data(show_spinner=False, max_entries=32)
def cached_numeric_column_summary(
    file_bytes: bytes,
    delimiter: str,
    col_name: str,
    decimal_separator: str = ".",
    name: str = "dataset.csv"
) -> Optional[Dict[str, Any]]:
    """Cached numerical statistics & IQR calculations with decimal separator support."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return None
    return get_numeric_column_summary(res.df, col_name, decimal_separator=decimal_separator)


@st.cache_data(show_spinner=False, max_entries=32)
def cached_categorical_summary(
    file_bytes: bytes,
    delimiter: str,
    category_col: str,
    numeric_col: Optional[str] = None,
    decimal_separator: str = ".",
    name: str = "dataset.csv"
) -> pd.DataFrame:
    """Cached categorical aggregations with min_count=1 summation and decimal separator."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return pd.DataFrame()
    return get_categorical_summary(res.df, category_col, numeric_col, decimal_separator=decimal_separator)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_space_only_rows(file_bytes: bytes, delimiter: str = ",", name: str = "dataset.csv") -> pd.DataFrame:
    """Cached filtering of rows containing space-only whitespace cells."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return pd.DataFrame()
    return get_space_only_rows(res.df)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_duplicate_rows(file_bytes: bytes, delimiter: str = ",", name: str = "dataset.csv") -> pd.DataFrame:
    """Cached filtering of duplicate rows."""
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return pd.DataFrame()
    return get_duplicate_rows(res.df)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_compare_dataset_structures(
    before_bytes: bytes,
    after_bytes: bytes,
    delimiter: str = ",",
    before_name: str = "before.csv",
    after_name: str = "after.csv"
) -> Dict[str, Any]:
    """Cached structural schema comparison."""
    b_res = load_csv(before_bytes, delimiter=delimiter, name=before_name)
    a_res = load_csv(after_bytes, delimiter=delimiter, name=after_name)
    if b_res.df is None or a_res.df is None:
        return {}
    return compare_dataset_structures(b_res.df, a_res.df)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_missing_values_comparison(
    before_bytes: bytes,
    after_bytes: bytes,
    delimiter: str,
    common_cols: tuple,
    before_name: str = "before.csv",
    after_name: str = "after.csv"
) -> pd.DataFrame:
    """Cached column-by-column missing value shift comparison."""
    b_res = load_csv(before_bytes, delimiter=delimiter, name=before_name)
    a_res = load_csv(after_bytes, delimiter=delimiter, name=after_name)
    if b_res.df is None or a_res.df is None:
        return pd.DataFrame()
    return get_missing_values_comparison(b_res.df, a_res.df, list(common_cols))


@st.cache_data(show_spinner=False, max_entries=16)
def cached_validate_id_column(
    before_bytes: bytes,
    after_bytes: bytes,
    delimiter: str,
    id_col: str,
    before_name: str = "before.csv",
    after_name: str = "after.csv"
) -> Tuple[bool, Optional[str]]:
    """Cached ID uniqueness and non-blank validation."""
    b_res = load_csv(before_bytes, delimiter=delimiter, name=before_name)
    a_res = load_csv(after_bytes, delimiter=delimiter, name=after_name)
    if b_res.df is None or a_res.df is None:
        return False, "Failed to load datasets for ID validation."
    return validate_id_column(b_res.df, a_res.df, id_col)


@st.cache_data(show_spinner="Comparing records…", max_entries=8)
def cached_compare_records(
    before_bytes: bytes,
    after_bytes: bytes,
    delimiter: str,
    id_col: str,
    before_name: str = "before.csv",
    after_name: str = "after.csv"
) -> Dict[str, Any]:
    """Cached record-level diff matching engine."""
    b_res = load_csv(before_bytes, delimiter=delimiter, name=before_name)
    a_res = load_csv(after_bytes, delimiter=delimiter, name=after_name)
    if b_res.df is None or a_res.df is None:
        return {}
    return compare_records(b_res.df, a_res.df, id_col)


@st.cache_data(show_spinner="Running checks…", max_entries=8)
def cached_infer_roles(file_bytes: bytes, delimiter: str = ",", name: str = "dataset.csv"):
    """Cached guess of the target, ID and time columns."""
    from core.checks import infer_roles
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    if res.df is None or res.df.empty:
        return {"target": None, "id": None, "time": None}
    return infer_roles(res.df)


@st.cache_data(show_spinner="Running checks…", max_entries=16)
def cached_run_checks(
    file_bytes: bytes,
    delimiter: str,
    name: str,
    decimal_separator: str,
    target: Optional[str],
    id_col: Optional[str],
    time_col: Optional[str],
    ignore_columns: Tuple[str, ...] = (),
    column_rules: Tuple[Tuple[Tuple[str, str], ...], ...] = (),
    custom_checks_key: str = "",
):
    """
    Cached readiness checks for one file, one set of column roles, the team's column rules and
    custom checks. `custom_checks_key` changes when a custom check file changes, so results refresh.
    """
    from core.checks import run_checks
    from core.column_rules import apply_rules
    from core.plugins import apply_custom_checks
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    df = res.df.drop(columns=[c for c in ignore_columns if c in res.df.columns]) if ignore_columns else res.df
    result = run_checks(df, {"target": target, "id": id_col, "time": time_col},
                        decimal_separator=decimal_separator)
    result = apply_rules(result, df, [dict(r) for r in column_rules], decimal_separator)
    return apply_custom_checks(result, df) if custom_checks_key else result


@st.cache_data(show_spinner="Running checks…", max_entries=16)
def cached_run_version_checks(
    before_bytes: bytes,
    after_bytes: bytes,
    delimiter: str,
    before_name: str,
    after_name: str,
    mode: str,
    target: Optional[str],
    id_col: Optional[str],
    time_col: Optional[str],
    ignore_columns: Tuple[str, ...] = (),
    thresholds: Tuple[Tuple[str, float], ...] = (),
    val_bytes: Optional[bytes] = None,
    val_name: Optional[str] = None,
    group_col: Optional[str] = None,
):
    """Cached two-file checks (new version, or train/test split with an optional validation set)."""
    from core.version_checks import SPLIT, run_split_checks, run_version_checks
    b = load_csv(before_bytes, delimiter=delimiter, name=before_name)
    a = load_csv(after_bytes, delimiter=delimiter, name=after_name)
    roles = {"target": target, "id": id_col, "time": time_col, "group": group_col}
    stem = lambda n: n.rsplit(".", 1)[0]  # noqa: E731
    if mode == SPLIT and val_bytes is not None:
        v = load_csv(val_bytes, delimiter=delimiter, name=val_name)
        return run_split_checks(b.df, a.df, v.df, roles, names=(stem(before_name), stem(after_name), stem(val_name)),
                                thresholds=dict(thresholds), ignore_columns=ignore_columns)
    return run_version_checks(
        b.df, a.df, mode, roles, names=(stem(before_name), stem(after_name)),
        thresholds=dict(thresholds), ignore_columns=ignore_columns,
    )


@st.cache_data(show_spinner="Measuring feature signal…", max_entries=16)
def cached_feature_signal(
    file_bytes: bytes,
    delimiter: str,
    name: str,
    decimal_separator: str,
    target: Optional[str],
    id_col: Optional[str],
    time_col: Optional[str],
    ignore_columns: Tuple[str, ...] = (),
):
    """Cached per-feature signal toward the target."""
    from core.feature_signal import feature_signal
    res = load_csv(file_bytes, delimiter=delimiter, name=name)
    df = res.df.drop(columns=[c for c in ignore_columns if c in res.df.columns]) if ignore_columns else res.df
    return feature_signal(df, {"target": target, "id": id_col, "time": time_col}, decimal_separator)
