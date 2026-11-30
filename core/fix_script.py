"""
Fix script: turn a readiness result into a pandas script the user can review and run.

The script reads the original file, applies the fixes for this file's findings in a
safe order, and writes a NEW file next to it. DATA-SCOPE itself never changes data;
the user runs the script. Fixes that need a person's judgement (leakage, mixed types,
repeated IDs) are written as commented-out lines with what to check first.

Order of steps:
  1. turn space-only cells and placeholders into empty cells
  2. normalise category spelling
  3. drop unusable columns (empty, single value)
  4. drop rows that cannot be used (no target, no ID)
  5. drop exact duplicate rows (after 1 and 2, so cleaned copies are caught too)
  then: steps for review, and notes for training time.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from core.checks import BLOCKING, PLACEHOLDER_TEXT, WARNING, CheckResult, Issue

SEVERITY = {BLOCKING: "Blocking", WARNING: "Warning"}


def _lit(x) -> str:
    return repr(x)


def _cols(issue: Issue) -> List[str]:
    return [str(c) for c in issue.columns]


def _sentinels(issue: Issue) -> Dict[str, List[str]]:
    """Numeric stand-ins (e.g. -999) the check flagged, per column."""
    out: Dict[str, List[str]] = {}
    for d in issue.details:
        vals = [v.strip() for v in str(d.get("values", "")).split(",")]
        nums = []
        for v in vals:
            try:
                float(v)
                nums.append(v)
            except ValueError:
                pass
        if nums:
            out[str(d["column"])] = nums
    return out


def _reader(file_name: str, delimiter: Optional[str], encoding: Optional[str]) -> List[str]:
    if encoding == "parquet":
        return ["df = pd.read_parquet(SOURCE)",
                "df = df.astype('string').fillna('').astype(str)   # same text view DATA-SCOPE checked"]
    if encoding == "excel":
        return ["df = pd.read_excel(SOURCE, sheet_name=0, dtype=str, keep_default_na=False)"]
    enc = encoding if encoding and encoding not in ("unknown",) else "utf-8-sig"
    return [f"df = pd.read_csv(SOURCE, sep={_lit(delimiter or ',')}, dtype=str, keep_default_na=False, "
            f"encoding={_lit(enc)})"]


def build_fix_script(result: CheckResult, file_name: str, delimiter: Optional[str], encoding: Optional[str],
                     sha256: str = "", app_version: str = "", ignored: Optional[List[str]] = None) -> str:
    by_check = {i.check: i for i in result.issues}
    target, id_col = result.roles.get("target"), result.roles.get("id")
    stem = file_name.rsplit(".", 1)[0]
    out_ext = {"parquet": "parquet", "excel": "csv"}.get(encoding, "csv")
    output = f"{stem}_fixed.{out_ext}"

    steps: List[List[str]] = []      # each step: lines
    review: List[List[str]] = []
    notes: List[str] = []

    def step(issue: Issue, lines: List[str]):
        steps.append([f"# {len(steps) + 1}. {issue.title}  [{SEVERITY.get(issue.severity, 'Note')}]"] + lines)

    def to_review(issue: Issue, lines: List[str]):
        review.append([f"# {issue.title}  [{SEVERITY.get(issue.severity, 'Note')}]"] + lines)

    # 1. space-only and placeholders -> empty
    if "space_only" in by_check:
        i = by_check["space_only"]
        step(i, [f"for col in {_cols(i)!r}:",
                 "    df[col] = df[col].where(df[col].str.strip() != '', '')"])
    if "placeholders" in by_check:
        i = by_check["placeholders"]
        lines = [f"PLACEHOLDERS = {sorted(PLACEHOLDER_TEXT)!r}",
                 f"for col in {_cols(i)!r}:",
                 "    df[col] = df[col].where(~df[col].str.strip().str.lower().isin(PLACEHOLDERS), '')"]
        sentinels = _sentinels(i)
        if sentinels:
            lines.append(f"SENTINELS = {sentinels!r}   # numbers used to mean 'missing' in these columns")
            lines += ["for col, values in SENTINELS.items():",
                      "    df[col] = df[col].where(~df[col].str.strip().isin(values), '')"]
        step(i, lines)

    # 2. category spelling
    if "category_variants" in by_check:
        i = by_check["category_variants"]
        step(i, [f"for col in {_cols(i)!r}:",
                 "    df[col] = df[col].str.strip().str.lower()"])

    # 3. unusable columns
    drop_cols: List[str] = []
    for check in ("empty_columns", "constant_columns"):
        if check in by_check:
            i = by_check[check]
            cols = [c for c in _cols(i) if c not in drop_cols and c not in (target, id_col)]
            if cols:
                drop_cols += cols
                step(i, [f"df = df.drop(columns={cols!r})"])

    # 4. unusable rows
    if "target_missing" in by_check and target:
        i = by_check["target_missing"]
        step(i, [f"df = df[df[{_lit(target)}].str.strip() != '']"])
    if "id_missing" in by_check and id_col:
        i = by_check["id_missing"]
        step(i, [f"df = df[df[{_lit(id_col)}].str.strip() != '']"])

    # 5. duplicates (after cleaning, so normalised copies are caught too)
    if "duplicate_rows" in by_check:
        step(by_check["duplicate_rows"], ["df = df.drop_duplicates()"])

    # For review: commented out on purpose.
    if "id_duplicates" in by_check and id_col:
        to_review(by_check["id_duplicates"], [
            f"# print(df[df[{_lit(id_col)}].duplicated(keep=False)].sort_values({_lit(id_col)}))",
            f"# df = df.drop_duplicates(subset=[{_lit(id_col)}], keep='last')   # only if the later row is the correct one",
        ])
    if "target_leakage" in by_check:
        i = by_check["target_leakage"]
        to_review(i, ["# Remove a column only if its value is NOT known before the outcome.",
                      f"# df = df.drop(columns={_cols(i)!r})"])
    if "mixed_types" in by_check:
        i = by_check["mixed_types"]
        lines = ["# Look at the text values first (units, thousands separators, typos); fix them, then:"]
        for d in i.details:
            lines.append(f"# df[{_lit(str(d['column']))}] = pd.to_numeric(df[{_lit(str(d['column']))}], errors='coerce')"
                         f"   # e.g. {d.get('examples', '')}")
        to_review(i, lines)
    if "conflicting_labels" in by_check:
        to_review(by_check["conflicting_labels"], [
            "# Rows with identical features but different targets: check the labels before dropping any.",
        ])
    if "id_like_features" in by_check:
        i = by_check["id_like_features"]
        to_review(i, [f"# Exclude from the model's features (keep in the file): {_cols(i)!r}"])
    for check in ("bad_dates", "future_dates"):
        if check in by_check:
            to_review(by_check[check], ["# Inspect these rows; fix the format or the source."])
    for i in result.issues:
        if i.check == "custom_check":
            to_review(i, [f"# Found by custom check {i.source}; see that file for what to do."])
        if i.check == "column_rule":
            to_review(i, [f"# {i.count:,} rows; most common values: "
                          + ", ".join(f"{d['value']} ({d['rows']})" for d in i.details[:5]),
                          "# Correct them at the source, or decide whether to drop these rows."])
    if "mostly_missing" in by_check:
        i = by_check["mostly_missing"]
        to_review(i, ["# Decide per column: drop it, or impute with an explicit missing-indicator.",
                      f"# df = df.drop(columns={_cols(i)!r})"])

    # Training-time notes: not fixes to the file.
    if "class_imbalance" in by_check or "rare_classes" in by_check:
        notes.append("Classes are imbalanced: use a stratified split and per-class metrics; consider class weights.")
    if "single_class" in by_check:
        notes.append("The target has one class: the export or filter is missing the other classes.")
    if "some_missing" in by_check:
        notes.append("Some cells are empty: choose an imputation strategy and use the same one at prediction time.")

    header = ['"""', f"Fix script for {file_name}, generated by DATA-SCOPE {app_version}".rstrip()]
    if sha256:
        header.append(f"Source SHA-256: {sha256}")
    header += [
        "",
        f"Reads {file_name}, applies the fixes below in order, and writes {output}.",
        "The original file is not changed. Review each step before running; delete any you disagree with.",
        "Steps under 'For review' are commented out on purpose: they need a person's judgement.",
    ]
    if ignored:
        header.append(f"Ignored in the check (kept unchanged here): {', '.join(map(str, ignored))}")
    header.append('"""')
    body = ["import pandas as pd", "",
            f"SOURCE = {_lit(file_name)}",
            f"OUTPUT = {_lit(output)}", ""]
    body += _reader(file_name, delimiter, encoding)
    body += ["rows_before, cols_before = df.shape", ""]
    if steps:
        for s in steps:
            body += s + [""]
    else:
        body += ["# No automatic fixes for this file's findings.", ""]
    if review:
        body += ["# " + "-" * 70, "# For review (commented out)", "# " + "-" * 70]
        for r in review:
            body += r + [""]
    if notes:
        body += ["# Notes for training time (not changes to the file):"] + [f"# - {n}" for n in notes] + [""]
    if encoding == "parquet":
        body += ["df.to_parquet(OUTPUT, index=False)"]
    else:
        body += ["df.to_csv(OUTPUT, index=False, encoding='utf-8-sig')"]
    body += ['print(f"{SOURCE}: {rows_before:,} rows x {cols_before} columns")',
             'print(f"{OUTPUT}: {len(df):,} rows x {df.shape[1]} columns")', ""]
    return "\n".join(header + [""] + body)


def fix_count(result: CheckResult) -> int:
    """How many findings the script would act on automatically (for the button label)."""
    auto = {"space_only", "placeholders", "category_variants", "empty_columns", "constant_columns",
            "duplicate_rows"}
    n = sum(1 for i in result.issues if i.check in auto)
    n += sum(1 for i in result.issues if i.check == "target_missing" and result.roles.get("target"))
    n += sum(1 for i in result.issues if i.check == "id_missing" and result.roles.get("id"))
    return n
