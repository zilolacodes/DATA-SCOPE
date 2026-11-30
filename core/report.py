"""
Data-Scope Comparison Audit Report Generator
Pure functional generator for comprehensive markdown comparison audit reports.
Zero external Streamlit dependencies.
"""

from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd


def build_report_filename(
    before_name: str,
    after_name: str,
    timestamp: Optional[datetime] = None
) -> str:
    """
    Generate markdown audit report filename:
    datascope_report_<before>_vs_<after>_<YYYYMMDD-HHMM>.md
    """
    b_stem = Path(before_name).stem if before_name else "before"
    a_stem = Path(after_name).stem if after_name else "after"
    if timestamp is None:
        ts_str = datetime.now().strftime("%Y%m%d-%H%M")
    elif isinstance(timestamp, str):
        ts_str = timestamp
    else:
        ts_str = timestamp.strftime("%Y%m%d-%H%M")
    return f"datascope_report_{b_stem}_vs_{a_stem}_{ts_str}.md"


def build_comparison_audit_report(
    before_name: str,
    after_name: str,
    before_bytes: bytes,
    after_bytes: bytes,
    before_encoding: Optional[str],
    after_encoding: Optional[str],
    delimiter: str,
    structure_diff: Dict[str, Any],
    missingness_df: pd.DataFrame,
    record_results: Optional[Dict[str, Any]] = None,
    timestamp: Optional[datetime] = None,
) -> str:
    """
    Generate a complete, structured Markdown audit report documenting dataset differences.

    Contents:
    1. File names, sizes, encodings, delimiter, timestamp
    2. Rows, columns, missing cells (BEFORE, AFTER, delta)
    3. Added, removed, shared columns
    4. Missingness shift per common column
    5. ID column used and Added / Removed / Changed / Unchanged counts
    """
    if timestamp is None:
        timestamp = datetime.now()
    timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")

    # Delimiter formatting
    if delimiter == "\t":
        delim_disp = "\\t (Tab)"
    elif delimiter == ";":
        delim_disp = "; (Semicolon)"
    elif delimiter == ",":
        delim_disp = ", (Comma)"
    else:
        delim_disp = repr(delimiter)

    b_size_mb = len(before_bytes) / (1024 * 1024)
    a_size_mb = len(after_bytes) / (1024 * 1024)
    b_enc = (before_encoding or "UNKNOWN").upper()
    a_enc = (after_encoding or "UNKNOWN").upper()

    # Column lists
    added_cols = structure_diff.get("added_cols", [])
    removed_cols = structure_diff.get("removed_cols", [])
    common_cols = structure_diff.get("common_cols", [])

    added_str = ", ".join(f"`{c}`" for c in added_cols) if added_cols else "_None_"
    removed_str = ", ".join(f"`{c}`" for c in removed_cols) if removed_cols else "_None_"
    common_str = ", ".join(f"`{c}`" for c in common_cols) if common_cols else "_None_"

    lines = [
        "# Data-Scope Comparison Audit Report",
        "",
        f"- **Generated:** {timestamp_str}",
        f"- **Active CSV Delimiter:** `{delim_disp}`",
        "",
        "## File Metadata",
        "",
        f"- **BEFORE Dataset (Baseline):** `{before_name}`",
        f"  - Size: {b_size_mb:.2f} MB ({len(before_bytes):,} bytes)",
        f"  - Encoding: {b_enc}",
        f"- **AFTER Dataset (Modified):** `{after_name}`",
        f"  - Size: {a_size_mb:.2f} MB ({len(after_bytes):,} bytes)",
        f"  - Encoding: {a_enc}",
        "",
        "## Structural Dimensions",
        "",
        "| Metric | BEFORE | AFTER | Delta |",
        "| :--- | :--- | :--- | :--- |",
        f"| **Total Rows** | {structure_diff['before_rows']:,} | {structure_diff['after_rows']:,} | {structure_diff['delta_rows']:+d} |",
        f"| **Total Columns** | {structure_diff['before_cols']:,} | {structure_diff['after_cols']:,} | {structure_diff['delta_cols']:+d} |",
        f"| **Missing Cells** | {structure_diff['before_missing']:,} | {structure_diff['after_missing']:,} | {structure_diff['delta_missing']:+d} |",
        "",
        "## Column Schema Analysis",
        "",
        f"- **Added Columns ({len(added_cols)}):** {added_str}",
        f"- **Removed Columns ({len(removed_cols)}):** {removed_str}",
        f"- **Shared Columns ({len(common_cols)}):** {common_str}",
        "",
        "## Missing-Value Shift by Common Column",
        "",
    ]

    # Missingness table
    if missingness_df is not None and not missingness_df.empty:
        lines.append("| Column Name | BEFORE Missing | AFTER Missing | Missing Shift | Direction |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for _, row in missingness_df.iterrows():
            col_name = row.get("Column Name", "")
            b_miss = row.get("BEFORE Missing", "")
            a_miss = row.get("AFTER Missing", "")
            # get_missing_values_comparison emits 'Delta' and 'Quality Trend'.
            # Reading 'Missing Shift'/'Direction' left both report columns blank.
            shift = row.get("Delta", row.get("Missing Shift", ""))
            direction = row.get("Quality Trend", row.get("Direction", ""))
            lines.append(f"| `{col_name}` | {b_miss} | {a_miss} | {shift} | {direction} |")
    else:
        lines.append("_No common columns available for missing-value shift evaluation._")

    lines.append("")
    lines.append("## Record-Level Matching")
    lines.append("")

    if record_results is not None:
        lines.extend([
            f"- **ID Column Used:** `{record_results.get('id_column', 'N/A')}`",
            f"- **Added Records:** {record_results.get('added_count', 0):,}",
            f"- **Removed Records:** {record_results.get('removed_count', 0):,}",
            f"- **Changed Records:** {record_results.get('changed_count', 0):,}",
            f"- **Unchanged Records:** {record_results.get('unchanged_count', 0):,}",
            f"- **Total Evaluated Records:** {record_results.get('total_records_evaluated', 0):,}",
        ])
    else:
        lines.append("_Record-level comparison was not performed or no valid identifier was selected._")

    lines.append("")
    lines.append("---")
    lines.append("*Report generated by Data-Scope (Zero-Mutation Dataset Inspector).*")
    lines.append("")

    return "\n".join(lines)
