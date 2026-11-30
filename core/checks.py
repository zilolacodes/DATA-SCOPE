"""
Data-Scope readiness checks.

Turns a parsed dataset into a verdict: each check passes, warns or blocks,
says what it found (with numbers), why that matters for model training, and
how to fix it. Nothing here modifies the DataFrame: every check reads from it.

Column roles (target, ID, time) drive the training-specific checks; they are
guessed by `infer_roles` and confirmed by the user in the interface.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

import pandas as pd

# Severity levels, most serious first.
BLOCKING = "blocking"
WARNING = "warning"
INFO = "info"
SEVERITY_ORDER = {BLOCKING: 0, WARNING: 1, INFO: 2}

READY = "Ready"
READY_WITH_WARNINGS = "Ready with warnings"
NOT_READY = "Not ready"

# Text that people type to mean "no value". Compared after trimming, case-insensitive.
PLACEHOLDER_TEXT = {
    "n/a", "na", "null", "none", "nan", "nil", "?", "-", "--", "missing",
    "unknown", "#n/a", "undefined", "not available",
}
# Numbers commonly used as stand-ins for missing values.
SENTINEL_NUMBERS = {-999.0, -9999.0, -99999.0, 999999.0, 9999999.0}

TARGET_NAME_HINTS = (
    "target", "label", "class", "outcome", "churn", "churned", "default",
    "is_fraud", "fraud", "survived", "y",
)
ID_NAME_PATTERN = re.compile(r"(^id$|_id$|^id_|\bid\b|uuid|guid|^key$|_key$|row.?id|order.?id)", re.I)
TIME_NAME_PATTERN = re.compile(r"(date|time|timestamp|_at$|^at_|created|updated|datetime|day$)", re.I)

MAX_CLASSES = 50          # a target with more distinct values is treated as numeric/regression
MAX_EXAMPLE_ROWS = 500    # rows kept per issue for the "view rows" table


@dataclass
class Issue:
    """One finding. `rows` holds row positions (0-based) for the example table."""
    check: str
    severity: str
    title: str
    why: str
    fix: str
    columns: List[str] = field(default_factory=list)
    count: int = 0
    details: List[Dict] = field(default_factory=list)
    rows: List[int] = field(default_factory=list)
    code: str = ""
    source: str = ""   # two-file checks: name of the file the example rows come from

    def to_dict(self) -> Dict:
        d = asdict(self)
        d["rows"] = d["rows"][:50]
        return d


@dataclass
class CheckResult:
    verdict: str
    issues: List[Issue]
    passed: List[str]
    roles: Dict[str, Optional[str]]
    n_rows: int
    n_cols: int

    @property
    def counts(self) -> Dict[str, int]:
        out = {BLOCKING: 0, WARNING: 0, INFO: 0}
        for i in self.issues:
            out[i.severity] += 1
        return out

    def to_dict(self) -> Dict:
        return {
            "verdict": self.verdict,
            "counts": self.counts,
            "roles": self.roles,
            "rows": self.n_rows,
            "columns": self.n_cols,
            "issues": [i.to_dict() for i in self.issues],
            "passed_checks": self.passed,
        }


# ------------------------------------------------------------------------------
# Vectorised helpers (all values are strings or NaN: the parser keeps text as-is)
# ------------------------------------------------------------------------------
def _text(s: pd.Series) -> pd.Series:
    return s.astype("string")


def _empty_mask(s: pd.Series) -> pd.Series:
    t = _text(s)
    return (t.isna() | (t == "")).fillna(True).astype(bool)


def _space_only_mask(s: pd.Series) -> pd.Series:
    t = _text(s)
    return ((t != "") & (t.str.strip() == "")).fillna(False).astype(bool)


def _missing_mask(s: pd.Series) -> pd.Series:
    return _empty_mask(s) | _space_only_mask(s)


def _numeric(s: pd.Series, decimal_separator: str = ".") -> pd.Series:
    """Parse to float where possible (NaN elsewhere). Never touches `s`."""
    t = _text(s).str.strip()
    if decimal_separator == ",":
        t = t.str.replace(",", ".", regex=False)
    return pd.to_numeric(t, errors="coerce")


def _numeric_share(s: pd.Series, decimal_separator: str = ".") -> float:
    present = ~_missing_mask(s)
    n = int(present.sum())
    if n == 0:
        return 0.0
    return float(_numeric(s[present], decimal_separator).notna().sum()) / n


class _Columns:
    """Parses each column once per run; checks share the results."""

    def __init__(self, df: pd.DataFrame, decimal_separator: str = "."):
        self.df = df
        self.ds = decimal_separator
        self._cache: Dict = {}

    def _get(self, kind, col, make):
        key = (kind, col)
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def text(self, col) -> pd.Series:
        return self._get("text", col, lambda: _text(self.df[col]))

    def counts(self, col) -> pd.Series:
        """Distinct raw values and how often each occurs (missing excluded)."""
        def make():
            vc = self.text(col).value_counts(dropna=True)
            return vc[vc.index.str.strip() != ""]
        return self._get("counts", col, make)

    def missing(self, col) -> pd.Series:
        def make():
            t = self.text(col)
            return (t.isna() | (t.str.strip() == "")).fillna(True).astype(bool)
        return self._get("missing", col, make)

    def num_of_values(self, col) -> pd.Series:
        """Numeric value of each distinct raw value (NaN when not a number)."""
        def make():
            vals = pd.Series(self.counts(col).index, dtype="string").str.strip()
            if self.ds == ",":
                vals = vals.str.replace(",", ".", regex=False)
            return pd.Series(pd.to_numeric(vals, errors="coerce").to_numpy(), index=self.counts(col).index)
        return self._get("numvals", col, make)

    def share(self, col) -> float:
        def make():
            c = self.counts(col)
            total = int(c.sum())
            if total == 0:
                return 0.0
            ok = self.num_of_values(col).notna().to_numpy()
            return float(c.to_numpy()[ok].sum()) / total
        return self._get("share", col, make)

    def mask_for(self, col, values) -> pd.Series:
        return self.text(col).isin(list(values)).fillna(False).astype(bool)


def _positions(mask: pd.Series) -> List[int]:
    idx = mask.to_numpy().nonzero()[0]
    return [int(i) for i in idx[:MAX_EXAMPLE_ROWS]]


def _n(k: int, one: str, many: str) -> str:
    """'1 row has' / '3 rows have': counts in titles read correctly."""
    return f"{k:,} {one if k == 1 else many}"


def _pct(n: int, total: int) -> str:
    if total == 0:
        return "0%"
    p = 100.0 * n / total
    return f"{p:.1f}%" if p >= 0.1 else "<0.1%"


# ------------------------------------------------------------------------------
# Column roles
# ------------------------------------------------------------------------------
def infer_roles(df: pd.DataFrame, decimal_separator: str = ".") -> Dict[str, Optional[str]]:
    """Guess which column is the target, the row ID and the timestamp."""
    n = len(df)
    roles: Dict[str, Optional[str]] = {"target": None, "id": None, "time": None}
    if n == 0:
        return roles

    # ID: named like an ID and (almost) unique per row.
    for col in df.columns:
        if ID_NAME_PATTERN.search(str(col)):
            present = df[col][~_missing_mask(df[col])]
            if len(present) and present.nunique() >= 0.98 * len(present):
                roles["id"] = col
                break

    # Time: named like a date and mostly parseable as one.
    for col in df.columns:
        if col == roles["id"] or not TIME_NAME_PATTERN.search(str(col)):
            continue
        present = _text(df[col][~_missing_mask(df[col])]).head(2000)
        if len(present) == 0 or _numeric_share(present) > 0.95:
            continue
        parsed = pd.to_datetime(present, errors="coerce", format="mixed")
        if parsed.notna().mean() >= 0.9:
            roles["time"] = col
            break

    # Target: an exact name hint wins; otherwise the last column if it looks like classes.
    lowered = {str(c).strip().lower(): c for c in df.columns}
    for hint in TARGET_NAME_HINTS:
        if hint in lowered and lowered[hint] not in (roles["id"], roles["time"]):
            roles["target"] = lowered[hint]
            break
    if roles["target"] is None:
        for col in df.columns:
            name = str(col).lower()
            if ("label" in name or "target" in name) and col not in (roles["id"], roles["time"]):
                roles["target"] = col
                break
    return roles


# ------------------------------------------------------------------------------
# Checks
# ------------------------------------------------------------------------------
def _check_duplicates(df, issues, passed, roles, feature_cols):
    dup = df.duplicated(keep=False)
    n_extra = int(df.duplicated().sum())
    if n_extra:
        issues.append(Issue(
            "duplicate_rows", WARNING,
            f"{_n(n_extra, 'duplicate row', 'duplicate rows')} ({_pct(n_extra, len(df))} of the file)",
            "Duplicates weigh some examples more than others, and if they land in both train and test they inflate the test score.",
            "Remove exact duplicates before splitting, unless repeated rows are real events.",
            count=n_extra, rows=_positions(dup),
            code="df = df.drop_duplicates()",
        ))
    else:
        passed.append("No duplicate rows")


def _check_missing(df, issues, passed, roles, feature_cols, cols: "_Columns"):
    n = len(df)
    empty_cols, heavy, light = [], [], []
    for col in df.columns:
        if col == roles.get("target"):
            continue
        m = int(cols.missing(col).sum())
        if m == n:
            empty_cols.append({"column": col, "missing": m, "share": "100%"})
        elif m >= 0.30 * n:
            heavy.append({"column": col, "missing": m, "share": _pct(m, n)})
        elif m > 0:
            light.append({"column": col, "missing": m, "share": _pct(m, n)})
    if empty_cols:
        issues.append(Issue(
            "empty_columns", WARNING,
            f"{len(empty_cols)} column{'s are' if len(empty_cols) > 1 else ' is'} completely empty",
            "An empty column carries no information and some libraries fail on it.",
            "Drop these columns.",
            columns=[d["column"] for d in empty_cols], count=len(empty_cols), details=empty_cols,
            code=f"df = df.drop(columns={[d['column'] for d in empty_cols]!r})",
        ))
    if heavy:
        issues.append(Issue(
            "mostly_missing", WARNING,
            f"{len(heavy)} column{'s are' if len(heavy) > 1 else ' is'} at least 30% empty",
            "Heavy imputation invents most of the column; the model learns the filling rule rather than the data.",
            "Decide per column: drop it, impute with an explicit 'missing' indicator, or find the source of the gaps.",
            columns=[d["column"] for d in heavy], count=len(heavy), details=heavy,
        ))
    if light:
        issues.append(Issue(
            "some_missing", INFO,
            f"{len(light)} column{'s have' if len(light) > 1 else ' has'} some empty cells",
            "Most models need a decision on missing values; the choice should be deliberate and the same at training and prediction time.",
            "Impute or drop rows, and record which you chose.",
            columns=[d["column"] for d in light], count=len(light), details=light,
        ))
    if not (empty_cols or heavy or light):
        passed.append("No empty cells")


def _check_space_only(df, issues, passed, roles, feature_cols):
    details, any_mask = [], pd.Series(False, index=df.index)
    for col in df.columns:
        m = _space_only_mask(df[col])
        c = int(m.sum())
        if c:
            details.append({"column": col, "cells": c})
            any_mask |= m
    if details:
        total = sum(d["cells"] for d in details)
        issues.append(Issue(
            "space_only", WARNING,
            f"{_n(total, 'cell contains', 'cells contain')} only spaces",
            "Most loaders read a space as real text, not as missing, so these cells become a hidden extra category.",
            "Treat them as missing when loading.",
            columns=[d["column"] for d in details], count=total, details=details, rows=_positions(any_mask),
            code="df = df.replace(r'^\\s+$', pd.NA, regex=True)",
        ))
    else:
        passed.append("No cells containing only spaces")


def _check_placeholders(df, issues, passed, roles, feature_cols, cols: "_Columns"):
    details, any_mask = [], pd.Series(False, index=df.index)
    for col in df.columns:
        if col == roles.get("id"):
            continue
        counts = cols.counts(col)
        raw = pd.Series(counts.index, index=counts.index, dtype="string")
        flagged = set(raw[raw.str.strip().str.lower().isin(PLACEHOLDER_TEXT)].index)
        if cols.share(col) >= 0.95:
            nums = cols.num_of_values(col)
            others = nums[~nums.isin(SENTINEL_NUMBERS)].abs()
            ceiling = float(others.quantile(0.99)) if len(others) else 0.0
            for v, x in nums[nums.isin(SENTINEL_NUMBERS)].items():
                # Only an extreme outlier is a stand-in for "missing"; 999999 in a column of
                # values up to 1.2 million is just a value.
                if abs(x) > 10 * max(ceiling, 1.0):
                    flagged.add(v)
        if flagged:
            c = int(counts[list(flagged)].sum())
            details.append({"column": col, "cells": c, "values": ", ".join(sorted(str(v).strip() for v in flagged)[:5])})
            any_mask |= cols.mask_for(col, flagged)
    if details:
        total = sum(d["cells"] for d in details)
        issues.append(Issue(
            "placeholders", WARNING,
            f"{total:,} {'cell uses' if total == 1 else 'cells use'} a placeholder such as \"N/A\" or -999 instead of being empty",
            "Models treat these as real values: -999 becomes a real age, \"unknown\" a real category.",
            "Convert them to missing values when loading.",
            columns=[d["column"] for d in details], count=total, details=details, rows=_positions(any_mask),
            code="df = df.replace(['N/A', 'NA', 'null', '?', '-999'], pd.NA)",
        ))
    else:
        passed.append("No placeholder values (N/A, null, -999)")


def _check_mixed_types(df, issues, passed, roles, feature_cols, cols: "_Columns"):
    details, any_mask = [], pd.Series(False, index=df.index)
    for col in df.columns:
        share = cols.share(col)
        if not (0.5 <= share < 1.0):
            continue
        counts = cols.counts(col)
        nums = cols.num_of_values(col)
        raw = pd.Series(counts.index, index=counts.index, dtype="string")
        is_placeholder = raw.str.strip().str.lower().isin(PLACEHOLDER_TEXT)
        bad_vals = list(raw[nums.isna().to_numpy() & ~is_placeholder.to_numpy()].index)
        if bad_vals:
            n_bad = int(counts[bad_vals].sum())
            details.append({"column": col, "non_numeric": n_bad, "numeric_share": f"{share:.1%}",
                            "examples": ", ".join(str(v) for v in bad_vals[:4])})
            any_mask |= cols.mask_for(col, bad_vals)
    if details:
        issues.append(Issue(
            "mixed_types", WARNING,
            f"{len(details)} mostly-numeric column{'s contain' if len(details) > 1 else ' contains'} text values",
            "One text value makes the whole column load as text, so it is silently dropped from numeric features or breaks encoding.",
            "Fix or remove the text values (often units, thousands separators or typos).",
            columns=[d["column"] for d in details], count=sum(d["non_numeric"] for d in details),
            details=details, rows=_positions(any_mask),
            code="df[col] = pd.to_numeric(df[col], errors='coerce')  # after reviewing the examples",
        ))
    else:
        passed.append("No mixed text and number columns")


def _check_category_variants(df, issues, passed, roles, feature_cols, cols: "_Columns"):
    details, any_mask = [], pd.Series(False, index=df.index)
    for col in df.columns:
        if col == roles.get("id") or cols.share(col) >= 0.95:
            continue
        counts = cols.counts(col)
        if len(counts) > 1000 or len(counts) == 0:
            continue
        raw = pd.Series(counts.index, index=counts.index, dtype="string")
        norm = raw.str.strip().str.lower()
        sizes = norm.value_counts()
        multi = sizes[sizes > 1].index
        if len(multi):
            variant_vals = list(raw[norm.isin(multi)].index)
            examples = []
            for k in list(multi)[:3]:
                vals = sorted(str(v) for v in raw[norm == k].index)[:3]
                examples.append(" / ".join(repr(v) for v in vals))
            details.append({"column": col, "groups": int(len(multi)), "examples": "; ".join(examples)})
            any_mask |= cols.mask_for(col, variant_vals)
    if details:
        issues.append(Issue(
            "category_variants", WARNING,
            f"{len(details)} column{'s spell' if len(details) > 1 else ' spells'} the same category in different ways",
            "\"Male\", \"male\" and \"male \" become three separate categories after encoding, splitting the signal.",
            "Trim spaces and normalise case before encoding.",
            columns=[d["column"] for d in details], count=sum(d["groups"] for d in details),
            details=details, rows=_positions(any_mask),
            code="df[col] = df[col].str.strip().str.lower()",
        ))
    else:
        passed.append("Categories are spelled consistently")


def _check_constant_and_idlike(df, issues, passed, roles, feature_cols, cols: "_Columns"):
    n = len(df)
    constant, idlike = [], []
    for col in feature_cols:
        present = df[col][~_missing_mask(df[col])]
        k = present.nunique()
        if k <= 1:
            constant.append({"column": col, "value": str(present.iloc[0]) if k == 1 else "(empty)"})
        elif (n >= 20 and k == len(present) and len(present) >= 0.95 * n
              and (cols.share(col) < 0.95 or ID_NAME_PATTERN.search(str(col)))):
            idlike.append({"column": col, "distinct": int(k)})
    if constant:
        issues.append(Issue(
            "constant_columns", WARNING,
            f"{len(constant)} column{'s have' if len(constant) > 1 else ' has'} a single value",
            "A column with one value cannot help a model and can break scaling (zero variance).",
            "Drop these columns.",
            columns=[d["column"] for d in constant], count=len(constant), details=constant,
            code=f"df = df.drop(columns={[d['column'] for d in constant]!r})",
        ))
    else:
        passed.append("No single-value columns")
    if idlike:
        issues.append(Issue(
            "id_like_features", INFO,
            f"{len(idlike)} column{'s are' if len(idlike) > 1 else ' is'} unique for every row",
            "A unique value per row (an ID, a name, a free-text field) lets a model memorise rows instead of learning patterns.",
            "Exclude these from the features, or mark one as the ID column.",
            columns=[d["column"] for d in idlike], count=len(idlike), details=idlike,
        ))


def _check_id_column(df, issues, passed, roles):
    col = roles.get("id")
    if not col or col not in df.columns:
        return
    s = df[col]
    miss = _missing_mask(s)
    dup = s.duplicated(keep=False) & ~miss
    if miss.any():
        issues.append(Issue(
            "id_missing", BLOCKING, f"{_n(int(miss.sum()), 'row has', 'rows have')} no ID in \"{col}\"",
            "Rows without an ID cannot be traced, joined or matched between versions.",
            "Fill or remove these rows, or choose a different ID column.",
            columns=[col], count=int(miss.sum()), rows=_positions(miss),
        ))
    if dup.any():
        n_ids = int(s[dup].nunique())
        issues.append(Issue(
            "id_duplicates", BLOCKING, f"{_n(n_ids, 'ID', 'IDs')} in \"{col}\" {'appears' if n_ids == 1 else 'appear'} more than once",
            "Repeated IDs make joins multiply rows and make version comparison ambiguous.",
            "Find out whether these are true duplicates or a key that needs a second column.",
            columns=[col], count=n_ids, rows=_positions(dup),
            code=f"df[df['{col}'].duplicated(keep=False)]",
        ))
    if not miss.any() and not dup.any():
        passed.append(f"ID column \"{col}\" is complete and unique")


def _check_target(df, issues, passed, roles, feature_cols):
    col = roles.get("target")
    if not col or col not in df.columns:
        return
    s = df[col]
    n = len(df)
    miss = _missing_mask(s)
    if miss.any():
        issues.append(Issue(
            "target_missing", BLOCKING, f"{_n(int(miss.sum()), 'row has', 'rows have')} no value in the target \"{col}\"",
            "Rows without a label cannot be used for supervised training and are often dropped silently.",
            "Remove these rows from the training set, or label them.",
            columns=[col], count=int(miss.sum()), rows=_positions(miss),
            code=f"df = df[df['{col}'].notna() & (df['{col}'].str.strip() != '')]",
        ))
    else:
        passed.append(f"Every row has a target value")

    labelled = s[~miss]
    counts = labelled.value_counts()
    k = len(counts)
    if k == 0:
        return
    if k == 1:
        issues.append(Issue(
            "single_class", BLOCKING, f"The target \"{col}\" has only one value",
            "A model cannot learn to separate classes when only one is present.",
            "Check the export or filter; the other classes are missing.",
            columns=[col], count=1,
        ))
        return
    if k <= MAX_CLASSES:
        largest, smallest = int(counts.iloc[0]), int(counts.iloc[-1])
        ratio = largest / max(smallest, 1)
        dist = [{"class": str(c), "rows": int(v), "share": _pct(int(v), len(labelled))} for c, v in counts.items()]
        if ratio >= 10:
            issues.append(Issue(
                "class_imbalance", WARNING,
                f"Classes are imbalanced: the largest is {ratio:,.0f}× the smallest",
                "Plain accuracy will look high while the rare class is ignored.",
                "Use a stratified split, per-class metrics (precision, recall, F1), and consider class weights.",
                columns=[col], count=k, details=dist,
                code=f"train_test_split(X, y, stratify=y, test_size=0.2, random_state=42)",
            ))
        else:
            passed.append(f"Classes are reasonably balanced (largest/smallest = {ratio:.1f}×)")
        rare = counts[counts < 10]
        if len(rare):
            issues.append(Issue(
                "rare_classes", WARNING,
                f"{len(rare)} class{'es have' if len(rare) > 1 else ' has'} fewer than 10 rows",
                "With so few examples the model cannot learn the class, and a split may leave it out of the test set entirely.",
                "Collect more examples, merge with a related class, or drop it deliberately.",
                columns=[col], count=len(rare),
                details=[{"class": str(c), "rows": int(v)} for c, v in rare.items()],
            ))

    # Identical features, different label.
    feats = [c for c in feature_cols if c != col]
    if feats:
        sub = df.loc[~miss, feats + [col]]
        g = sub.groupby(feats, dropna=False, sort=False)[col].transform("nunique")
        conflict = pd.Series(False, index=df.index)
        conflict.loc[sub.index] = (g > 1).to_numpy()
        if conflict.any():
            issues.append(Issue(
                "conflicting_labels", BLOCKING,
                f"{_n(int(conflict.sum()), 'row has', 'rows have')} identical features but different targets",
                "The model is asked to give two answers to the same question; this caps accuracy and often means a labelling error.",
                "Review these rows; fix the labels or add the feature that tells them apart.",
                columns=[col], count=int(conflict.sum()), rows=_positions(conflict),
            ))
        else:
            passed.append("No conflicting labels")

    # Leakage scan: a single feature that determines the target exactly.
    if k <= MAX_CLASSES and n >= 20:
        leaks = []
        y = labelled
        for f in feats:
            x = _text(df.loc[~miss, f])
            kx = x.nunique(dropna=False)
            if kx < 2 or kx > 0.5 * len(x):
                continue
            purity = pd.DataFrame({"x": x, "y": y}).groupby("x", dropna=False)["y"].nunique()
            if (purity == 1).all():
                leaks.append({"column": f, "distinct_values": int(kx)})
        if leaks:
            issues.append(Issue(
                "target_leakage", BLOCKING,
                f"{len(leaks)} column{'s predict' if len(leaks) > 1 else ' predicts'} the target perfectly",
                "Each value of these columns maps to exactly one target value. That is almost always leakage: information recorded after or because of the outcome.",
                "Confirm the value is known before the outcome; if not, remove the column.",
                columns=[d["column"] for d in leaks], count=len(leaks), details=leaks,
            ))
        else:
            passed.append("Leakage scan: no feature predicts the target perfectly")


def _check_time(df, issues, passed, roles):
    col = roles.get("time")
    if not col or col not in df.columns:
        return
    s = _text(df[col])
    present = ~_missing_mask(df[col])
    parsed = pd.to_datetime(s.where(present), errors="coerce", format="mixed")
    bad = present & parsed.isna()
    if bad.any():
        issues.append(Issue(
            "bad_dates", WARNING, f"{_n(int(bad.sum()), 'value', 'values')} in \"{col}\" {'is not a readable date' if int(bad.sum()) == 1 else 'are not readable dates'}",
            "Unreadable dates become missing at training time and can break time-based splits.",
            "Fix the format or remove these rows.",
            columns=[col], count=int(bad.sum()), rows=_positions(bad),
        ))
    future = (parsed > pd.Timestamp.now()).fillna(False).astype(bool)
    if future.any():
        issues.append(Issue(
            "future_dates", WARNING, f"{_n(int(future.sum()), 'date', 'dates')} in \"{col}\" {'is' if int(future.sum()) == 1 else 'are'} in the future",
            "Future timestamps usually mean a data-entry error or a timezone/format mix-up (day and month swapped).",
            "Check these rows.",
            columns=[col], count=int(future.sum()), rows=_positions(future),
        ))
    if not bad.any() and not future.any():
        lo, hi = parsed.min(), parsed.max()
        passed.append(f"Dates in \"{col}\" are valid ({lo:%Y-%m-%d} to {hi:%Y-%m-%d})")


def run_checks(
    df: pd.DataFrame,
    roles: Optional[Dict[str, Optional[str]]] = None,
    decimal_separator: str = ".",
) -> CheckResult:
    """Run every readiness check and return the verdict. `df` is not modified."""
    roles = dict(roles or {"target": None, "id": None, "time": None})
    for k in ("target", "id", "time"):
        roles.setdefault(k, None)
        if roles[k] not in df.columns:
            roles[k] = None
    feature_cols = [c for c in df.columns if c not in (roles["target"], roles["id"], roles["time"])]

    issues: List[Issue] = []
    passed: List[str] = []
    cols = _Columns(df, decimal_separator)
    if len(df):
        _check_id_column(df, issues, passed, roles)
        _check_target(df, issues, passed, roles, feature_cols)
        _check_duplicates(df, issues, passed, roles, feature_cols)
        _check_missing(df, issues, passed, roles, feature_cols, cols)
        _check_space_only(df, issues, passed, roles, feature_cols)
        _check_placeholders(df, issues, passed, roles, feature_cols, cols)
        _check_mixed_types(df, issues, passed, roles, feature_cols, cols)
        _check_category_variants(df, issues, passed, roles, feature_cols, cols)
        _check_constant_and_idlike(df, issues, passed, roles, feature_cols, cols)
        _check_time(df, issues, passed, roles)

    issues.sort(key=lambda i: (SEVERITY_ORDER[i.severity], -i.count))
    if any(i.severity == BLOCKING for i in issues):
        verdict = NOT_READY
    elif any(i.severity == WARNING for i in issues):
        verdict = READY_WITH_WARNINGS
    else:
        verdict = READY
    return CheckResult(verdict, issues, passed, roles, len(df), len(df.columns))
