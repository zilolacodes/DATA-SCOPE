"""
Data-Scope Comparative Analysis Engine
Provides exact structural comparison, schema diffing, aligned missing-cell
evaluation, and string-preserving ID-based record matching.
"""

from typing import Dict, Any, Tuple, Optional, List
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd

from .parsing import count_missing_cells, is_missing_cell, count_predicate


def compare_dataset_structures(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame
) -> Dict[str, Any]:
    """Calculate structural differences, schemas, and missing cell deltas."""
    before_rows = len(before_df)
    after_rows = len(after_df)
    delta_rows = after_rows - before_rows

    before_cols = list(before_df.columns)
    after_cols = list(after_df.columns)
    delta_cols = len(after_cols) - len(before_cols)

    before_missing_info = count_missing_cells(before_df)
    after_missing_info = count_missing_cells(after_df)

    before_missing = before_missing_info["total_missing"]
    after_missing = after_missing_info["total_missing"]
    delta_missing = after_missing - before_missing

    before_col_set = set(before_cols)
    after_col_set = set(after_cols)

    added_cols = [c for c in after_cols if c not in before_col_set]
    removed_cols = [c for c in before_cols if c not in after_col_set]
    common_cols = [c for c in before_cols if c in after_col_set]

    return {
        "before_rows": before_rows,
        "after_rows": after_rows,
        "delta_rows": delta_rows,
        "before_cols": len(before_cols),
        "after_cols": len(after_cols),
        "delta_cols": delta_cols,
        "before_missing": before_missing,
        "after_missing": after_missing,
        "delta_missing": delta_missing,
        "before_missing_breakdown": before_missing_info,
        "after_missing_breakdown": after_missing_info,
        "added_cols": added_cols,
        "removed_cols": removed_cols,
        "common_cols": common_cols,
    }


def get_missing_values_comparison(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame,
    common_cols: List[str]
) -> pd.DataFrame:
    """Compare missing-value counts for all common columns aligned by column name."""
    records = []
    for col in common_cols:
        b_series = before_df[col]
        a_series = after_df[col]

        b_miss = count_predicate(b_series, is_missing_cell)
        a_miss = count_predicate(a_series, is_missing_cell)
        delta = a_miss - b_miss

        if delta > 0:
            status = f"+{delta} (Increased)"
        elif delta < 0:
            status = f"{delta} (Decreased)"
        else:
            status = "0 (No Change)"

        records.append({
            "Column Name": col,
            "BEFORE Missing": b_miss,
            "AFTER Missing": a_miss,
            "Delta": f"{'+' if delta > 0 else ''}{delta}",
            "Quality Trend": status,
        })

    return pd.DataFrame(records)


def find_valid_id_columns(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame
) -> List[str]:
    """
    Find all shared columns between BEFORE and AFTER datasets that qualify as valid IDs:
    - Present in both datasets.
    - No blanks or whitespace-only cells in either dataset.
    - 100% unique values in both datasets.
    """
    valid_cols = []
    common = [c for c in before_df.columns if c in after_df.columns]
    for col in common:
        b_id = before_df[col].astype(str)
        a_id = after_df[col].astype(str)

        # Check blanks
        b_has_blank = count_predicate(b_id, lambda x: x == "" or x.strip() == "") > 0
        a_has_blank = count_predicate(a_id, lambda x: x == "" or x.strip() == "") > 0
        if b_has_blank or a_has_blank:
            continue

        # Check uniqueness
        if b_id.duplicated().any() or a_id.duplicated().any():
            continue

        valid_cols.append(col)
    return valid_cols


def validate_id_column(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame,
    id_col: str
) -> Tuple[bool, Optional[str]]:
    """
    Validate that an ID column meets all criteria for record matching:
    1. Exists in both datasets.
    2. Contains no blanks or whitespace-only cells in BEFORE.
    3. Contains no blanks or whitespace-only cells in AFTER.
    4. Has 100% unique values in BEFORE.
    5. Has 100% unique values in AFTER.

    If id_col exists in only one file, explains which file is missing it
    and lists shared columns that ARE valid IDs as suggestions.
    """
    b_has = id_col in before_df.columns
    a_has = id_col in after_df.columns

    if b_has and not a_has:
        suggestions = find_valid_id_columns(before_df, after_df)
        sugg_text = (
            f" Suggested valid shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}."
            if suggestions
            else " No shared columns meet the criteria for a unique ID (unique values with no blanks)."
        )
        return False, f"ID column `{id_col}` exists only in the BEFORE dataset (missing in AFTER).{sugg_text}"

    if a_has and not b_has:
        suggestions = find_valid_id_columns(before_df, after_df)
        sugg_text = (
            f" Suggested valid shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}."
            if suggestions
            else " No shared columns meet the criteria for a unique ID (unique values with no blanks)."
        )
        return False, f"ID column `{id_col}` exists only in the AFTER dataset (missing in BEFORE).{sugg_text}"

    if not b_has and not a_has:
        suggestions = find_valid_id_columns(before_df, after_df)
        sugg_text = (
            f" Suggested valid shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}."
            if suggestions
            else ""
        )
        return False, f"ID column `{id_col}` does not exist in either dataset.{sugg_text}"

    # Check blank or whitespace in BEFORE
    b_id = before_df[id_col].astype(str)
    b_blanks = count_predicate(b_id, lambda x: x == "" or x.strip() == "")
    if b_blanks > 0:
        suggestions = [c for c in find_valid_id_columns(before_df, after_df) if c != id_col]
        sugg_text = f" Suggested alternative shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}." if suggestions else ""
        return False, f"Found {b_blanks} blank or whitespace-only value(s) in BEFORE dataset.{sugg_text}"

    # Check blank or whitespace in AFTER
    a_id = after_df[id_col].astype(str)
    a_blanks = count_predicate(a_id, lambda x: x == "" or x.strip() == "")
    if a_blanks > 0:
        suggestions = [c for c in find_valid_id_columns(before_df, after_df) if c != id_col]
        sugg_text = f" Suggested alternative shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}." if suggestions else ""
        return False, f"Found {a_blanks} blank or whitespace-only value(s) in AFTER dataset.{sugg_text}"

    # Check uniqueness in BEFORE
    b_dups = int(b_id.duplicated().sum())
    if b_dups > 0:
        suggestions = [c for c in find_valid_id_columns(before_df, after_df) if c != id_col]
        sugg_text = f" Suggested alternative shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}." if suggestions else ""
        return False, f"Found {b_dups} duplicate ID value(s) in BEFORE dataset.{sugg_text}"

    # Check uniqueness in AFTER
    a_dups = int(a_id.duplicated().sum())
    if a_dups > 0:
        suggestions = [c for c in find_valid_id_columns(before_df, after_df) if c != id_col]
        sugg_text = f" Suggested alternative shared ID column(s): {', '.join(f'`{c}`' for c in suggestions)}." if suggestions else ""
        return False, f"Found {a_dups} duplicate ID value(s) in AFTER dataset.{sugg_text}"

    return True, None


def compare_records(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame,
    id_col: str
) -> Dict[str, Any]:
    """
    Perform exact string-based, non-positional record matching.
    Preserves leading zeros and distinguishes Added, Removed, Changed, and Unchanged.
    Includes 'Changed Columns' listing differing fields and 'Field Modifications' with cell transitions.
    """
    # Preserve exact strings
    b_ids = [str(x) for x in before_df[id_col]]
    a_ids = [str(x) for x in after_df[id_col]]

    b_set = set(b_ids)
    a_set = set(a_ids)

    added_ids = [i for i in a_ids if i not in b_set]
    removed_ids = [i for i in b_ids if i not in a_set]
    common_ids = [i for i in a_ids if i in b_set]

    # Shared columns to compare excluding ID
    shared_cols = [c for c in before_df.columns if c in after_df.columns and c != id_col]

    # Align the two files by ID once (the last row wins for a repeated ID, as with a dict),
    # then compare whole columns instead of row dictionaries cell by cell.
    b_pos = {i: p for p, i in enumerate(b_ids)}
    a_pos = {i: p for p, i in enumerate(a_ids)}
    bi = np.fromiter((b_pos[i] for i in common_ids), dtype=np.int64, count=len(common_ids))
    ai = np.fromiter((a_pos[i] for i in common_ids), dtype=np.int64, count=len(common_ids))

    def _as_text(frame: pd.DataFrame, col, positions: np.ndarray) -> np.ndarray:
        values = frame[col].to_numpy(dtype=object)[positions]
        return np.array([v if isinstance(v, str) else str(v) for v in values], dtype=object)

    b_text, a_text, differs = {}, {}, {}
    any_change = np.zeros(len(common_ids), dtype=bool)
    for col in shared_cols:
        b_text[col] = _as_text(before_df, col, bi)
        a_text[col] = _as_text(after_df, col, ai)
        differs[col] = b_text[col] != a_text[col]
        any_change |= differs[col]

    changed_records = []
    unchanged_records = []
    diff_rows = []

    # Process Added records
    for i in added_ids:
        diff_rows.append({
            "Record ID": i,
            "Status": ":green-background[**Added**]",
            "Raw Status": "Added",
            "Changed Columns": "-",
            "Field Modifications": "New record present only in AFTER dataset.",
        })

    # Process Removed records
    for i in removed_ids:
        diff_rows.append({
            "Record ID": i,
            "Status": ":red-background[**Removed**]",
            "Raw Status": "Removed",
            "Changed Columns": "-",
            "Field Modifications": "Historical record missing in AFTER dataset.",
        })

    # Process Common records (in AFTER order)
    for k, i in enumerate(common_ids):
        if any_change[k]:
            changed_cols = [col for col in shared_cols if differs[col][k]]
            field_diffs = [f"`{col}`: '{b_text[col][k]}' -> '{a_text[col][k]}'" for col in changed_cols]
            changed_records.append(i)
            diff_rows.append({
                "Record ID": i,
                "Status": ":orange-background[**Changed**]",
                "Raw Status": "Changed",
                "Changed Columns": ", ".join(changed_cols),
                "Field Modifications": "; ".join(field_diffs),
            })
        else:
            unchanged_records.append(i)
            diff_rows.append({
                "Record ID": i,
                "Status": ":gray-background[**Unchanged**]",
                "Raw Status": "Unchanged",
                "Changed Columns": "-",
                "Field Modifications": "All comparable fields identical.",
            })

    diff_df = pd.DataFrame(diff_rows)

    # Check for IDs that differ only by leading or trailing whitespace
    added_stripped = {str(i).strip(): str(i) for i in added_ids}
    removed_stripped = {str(i).strip(): str(i) for i in removed_ids}
    ws_conflict = set(added_stripped.keys()) & set(removed_stripped.keys())
    whitespace_warning = None
    if ws_conflict:
        example_clean = next(iter(ws_conflict))
        b_ex = removed_stripped[example_clean]
        a_ex = added_stripped[example_clean]
        whitespace_warning = (
            f"Identifiers detected that differ only by leading or trailing whitespace (e.g. {repr(b_ex)} vs {repr(a_ex)}). "
            "Under strict zero-mutation matching, they are treated as distinct records."
        )

    return {
        "id_column": id_col,
        "added_count": len(added_ids),
        "removed_count": len(removed_ids),
        "changed_count": len(changed_records),
        "unchanged_count": len(unchanged_records),
        "total_records_evaluated": len(diff_rows),
        "diff_dataframe": diff_df,
        "whitespace_warning": whitespace_warning,
    }


def check_identical_datasets(
    before_df: pd.DataFrame,
    after_df: pd.DataFrame,
    record_results: Optional[Dict[str, Any]] = None
) -> bool:
    """Determine whether the two datasets are truly identical in schema, size, and values."""
    if list(before_df.columns) != list(after_df.columns):
        return False
    if len(before_df) != len(after_df):
        return False

    if record_results is not None:
        return (
            record_results["added_count"] == 0
            and record_results["removed_count"] == 0
            and record_results["changed_count"] == 0
            and record_results["unchanged_count"] == len(before_df)
        )

    # Fallback direct dataframe equality check
    return before_df.equals(after_df)


def sanitize_cell_for_csv_export(val: Any) -> Any:
    """
    Sanitize a cell value to prevent CSV formula injection (DDE / Excel injection).
    Any text starting with '=', '+', '-', '@', '\t', or '\r' is prefixed with a single quote ',
    EXCEPT for plain numbers like '-5' or '+3.2'.
    """
    if val is None or pd.isna(val):
        return ""
    val_str = str(val)
    if not val_str:
        return ""

    first_char = val_str[0]
    if first_char in ("=", "+", "-", "@", "\t", "\r"):
        if first_char in ("+", "-"):
            try:
                float(val_str)
                return val_str
            except ValueError:
                pass
        return "'" + val_str

    return val_str


def prepare_diff_export_csv(diff_df: pd.DataFrame) -> bytes:
    """
    Produce a sanitized, Excel-friendly UTF-8-SIG encoded CSV bytes object from record diffs.
    Applies formula injection protection without mutating the original dataframe.
    """
    # Only cells that start with a risky character need the full check; every other cell is
    # just its text (empty for missing). Same output as mapping sanitize_cell_for_csv_export.
    out = {}
    for col in diff_df.columns:
        s = diff_df[col].astype(object)
        na = s.isna().to_numpy()
        text = pd.Series([("" if m else (v if isinstance(v, str) else str(v))) for v, m in zip(s, na)],
                         index=s.index, dtype=object)
        risky = text.str[:1].isin(["=", "+", "-", "@", "\t", "\r"]).to_numpy()
        if risky.any():
            text[risky] = [sanitize_cell_for_csv_export(v) for v in text[risky]]
        out[col] = text
    sanitized_df = pd.DataFrame(out, index=diff_df.index)
    csv_text = sanitized_df.to_csv(index=False)
    return csv_text.encode("utf-8-sig")


def build_diff_filename(
    before_name: str,
    after_name: str,
    timestamp: Optional[Any] = None
) -> str:
    """
    Generate Excel-friendly diff export filename:
    datascope_diff_<before>_vs_<after>_<YYYYMMDD-HHMM>.csv
    """
    b_stem = Path(before_name).stem if before_name else "before"
    a_stem = Path(after_name).stem if after_name else "after"
    if timestamp is None:
        ts_str = datetime.now().strftime("%Y%m%d-%H%M")
    elif isinstance(timestamp, str):
        ts_str = timestamp
    else:
        ts_str = timestamp.strftime("%Y%m%d-%H%M")
    return f"datascope_diff_{b_stem}_vs_{a_stem}_{ts_str}.csv"

