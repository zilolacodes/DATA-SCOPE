"""
Two-file checks: is the new file safe to use, given the previous one?

Two situations, one engine:

  VERSION  the new file replaces the previous one (a fresh export, a re-pull).
           Question: did anything change that would break or silently shift a model?

  SPLIT    the two files are a training set and a test (or validation) set.
           Question: is the test set independent of, and comparable to, the training set?

Results use the same Issue / severity / verdict vocabulary as core.checks, so the
interface and the reports treat single-file and two-file runs identically.
Example rows always refer to the second file (the new version, or the test set).
Neither DataFrame is modified.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional

import pandas as pd

from core.checks import (
    BLOCKING, WARNING, INFO, SEVERITY_ORDER, READY, READY_WITH_WARNINGS, NOT_READY,
    MAX_CLASSES, ID_NAME_PATTERN, CheckResult, Issue,
    _Columns, _missing_mask, _pct, _positions, _text,
)
import numpy as np

VERSION = "version"
SPLIT = "split"

# Thresholds. Kept together so the report can print them.
MISSING_SHIFT_WARN_PP = 5.0      # empty-cell share rose by at least this many percentage points
MISSING_SHIFT_BLOCK_PP = 25.0
ROW_DROP_WARN = 0.20             # new version lost at least 20 % of rows
MEAN_SHIFT_WARN = 0.5            # |difference in means| / pooled standard deviation
CATEGORY_SHARE_WARN_PP = 10.0    # a category's share moved by at least this many points
MAX_CATEGORIES = 50              # columns with more distinct values are not treated as categories
MIN_Z = 3.0                      # a shift must also be this many standard errors from zero (not sampling noise)

THRESHOLDS = {
    "missing_shift_warn_pp": MISSING_SHIFT_WARN_PP,
    "missing_shift_block_pp": MISSING_SHIFT_BLOCK_PP,
    "row_drop_warn": ROW_DROP_WARN,
    "mean_shift_warn_sd": MEAN_SHIFT_WARN,
    "category_share_warn_pp": CATEGORY_SHARE_WARN_PP,
    "max_categories": MAX_CATEGORIES,
    "min_z": MIN_Z,
}

METHODS = [
    ("Column changes", "Columns present in only one file. A removed column blocks: code that expects it will fail. "
     "In a train/test split any difference in columns blocks."),
    ("Type changes", "A column counts as numeric when at least 95% of its filled cells are numbers. "
     "Flags columns that are numeric in one file and text in the other."),
    ("Empty-cell shift", f"Share of empty or space-only cells per column. Warns at +{MISSING_SHIFT_WARN_PP:g} percentage "
     f"points, blocks at +{MISSING_SHIFT_BLOCK_PP:g}."),
    ("Mean shift", f"For numeric columns: difference in means divided by the pooled standard deviation. "
     f"Warns at {MEAN_SHIFT_WARN:g} or more, when the difference is also at least {MIN_Z:g} standard errors."),
    ("Category changes", f"For text columns with at most {MAX_CATEGORIES} distinct values that are not unique per row: "
     f"values that appear in only one file, and any value whose share moved by {CATEGORY_SHARE_WARN_PP:g} points or more "
     f"(and by at least {MIN_Z:g} standard errors, so sampling noise is not reported)."),
    ("Target classes", "Classes in the second file that never appear in the first. In a split this blocks: "
     "the model has never seen that class."),
    ("Overlap (split only)", "Rows present in both files, matched on the ID column if set, otherwise on every "
     "shared column except the ID. Any overlap blocks."),
    ("Near duplicates (split only)", "Rows equal on every feature (ID, target, time, group and ID-like columns "
     "excluded) once spaces and capitalisation are ignored, not already counted as shared. Runs only with at least "
     "two features, one of which has 20 or more distinct values (and 20% of rows), so chance matches are not reported."),
    ("Groups (split only)", "When a group column is set (customer, patient, device): any group with rows on both "
     "sides of the split blocks."),
    ("Time order (split only)", "When a time column is set: test rows dated earlier than the latest training row. "
     "Reported as a warning because a random split is sometimes intended."),
]


# ------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------
def _plural(n: int, one: str, many: Optional[str] = None) -> str:
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def _share_moved(sb: pd.Series, sa: pd.Series, nb: int, na: int, t: dict):
    """
    Largest change in category share (percentage points) that is both at least
    t["category_share_warn_pp"] and statistically clear (two-proportion z >= t["min_z"]).
    Returns (value, points) or None.
    """
    moved = sa.subtract(sb, fill_value=0)
    for v in moved.abs().sort_values(ascending=False).index:
        pts = float(moved[v])
        if abs(pts) < t["category_share_warn_pp"]:
            return None
        p1, p2 = sb.get(v, 0) / 100, sa.get(v, 0) / 100
        pool = (p1 * nb + p2 * na) / (nb + na)
        se = math.sqrt(pool * (1 - pool) * (1 / nb + 1 / na)) if nb and na else 0
        if se == 0 or abs(p2 - p1) / se >= t["min_z"]:
            return v, pts
    return None


def _is_numeric(cols: _Columns, c) -> bool:
    return cols.share(c) >= 0.95


def _is_category(cols: _Columns, c, t: dict) -> bool:
    counts = cols.counts(c)
    present, k = int(counts.sum()), len(counts)
    return present > 0 and k <= t["max_categories"] and not (k > 3 and k > 0.5 * present)


def _num_stats(cols: _Columns, c):
    """
    (n, mean, sample variance, min, max) of a column's numeric cells.
    Computed from each distinct value and its count, so a column is never parsed cell by cell.
    """
    vals = cols.num_of_values(c).to_numpy(dtype=float)
    w = cols.counts(c).to_numpy(dtype=float)
    ok = ~np.isnan(vals)
    x, w = vals[ok], w[ok]
    n = w.sum()
    if n < 2:
        return None
    mean = float((w * x).sum() / n)
    var = float((w * (x - mean) ** 2).sum() / (n - 1))
    return int(n), mean, var, float(x.min()), float(x.max())


def _shares(cols: _Columns, c) -> pd.Series:
    counts = cols.counts(c)
    return counts / counts.sum() * 100


# ------------------------------------------------------------------------------
# individual checks
# ------------------------------------------------------------------------------
def _check_columns(b, a, mode, issues, passed, names):
    removed = [c for c in b.columns if c not in a.columns]
    added = [c for c in a.columns if c not in b.columns]
    first, second = names
    if mode == SPLIT:
        if removed or added:
            details = ([{"column": c, "only_in": first} for c in removed] +
                       [{"column": c, "only_in": second} for c in added])
            issues.append(Issue(
                "split_columns_differ", BLOCKING,
                f"The two files have different columns ({len(removed) + len(added)} not shared)",
                "A model trained on one set of columns cannot be evaluated on another.",
                "Split both files from the same source table, after column selection.",
                columns=removed + added, count=len(removed) + len(added), details=details,
            ))
        else:
            passed.append("Both files have the same columns")
        return
    if removed:
        issues.append(Issue(
            "columns_removed", BLOCKING,
            f"{_plural(len(removed), 'column')} from the previous version {'is' if len(removed) == 1 else 'are'} missing",
            "Training and prediction code that selects these columns will fail, or silently drop features.",
            "Restore the columns in the export, or update the pipeline and retrain on purpose.",
            columns=removed, count=len(removed), details=[{"column": c} for c in removed],
        ))
    if added:
        issues.append(Issue(
            "columns_added", INFO,
            f"{_plural(len(added), 'new column')} in the new version",
            "New columns are ignored by an existing model until it is retrained. Check none of them is filled after the outcome (leakage).",
            "Decide whether to use them as features.",
            columns=added, count=len(added), details=[{"column": c} for c in added],
        ))
    shared_b = [c for c in b.columns if c in a.columns]
    shared_a = [c for c in a.columns if c in b.columns]
    if shared_b != shared_a:
        issues.append(Issue(
            "columns_reordered", WARNING,
            "Columns are in a different order",
            "Code that reads columns by position (NumPy arrays, iloc, some model files) will feed values into the wrong features.",
            "Select columns by name, or restore the original order.",
            columns=shared_a, count=len(shared_a),
            code=f"df_new = df_new[{shared_b[:6]!r}{' + ...' if len(shared_b) > 6 else ''}]",
        ))
    if not removed and not added and shared_b == shared_a:
        passed.append("Same columns in the same order")


def _check_rows(b, a, mode, issues, passed, names, t):
    nb, na = len(b), len(a)
    if mode == SPLIT:
        if na == 0:
            issues.append(Issue("split_empty", BLOCKING, f"\"{names[1]}\" has no rows",
                                "Nothing to evaluate on.", "Check the split."))
        return
    if nb and (nb - na) / nb >= t["row_drop_warn"]:
        issues.append(Issue(
            "rows_dropped", WARNING,
            f"The new version has {(nb - na) / nb:.0%} fewer rows ({nb:,} → {na:,})",
            "A large drop often means a filter, a failed join or a partial export, and changes what the model learns.",
            "Confirm the drop is intended before retraining.",
            count=nb - na, details=[{"previous_rows": nb, "new_rows": na}],
        ))
    else:
        passed.append(f"Row count {nb:,} → {na:,}")


def _check_types(cb, ca, shared, issues, passed, names):
    details = []
    for c in shared:
        nb, na = _is_numeric(cb, c), _is_numeric(ca, c)
        if nb != na and len(cb.counts(c)) and len(ca.counts(c)):
            details.append({"column": c, names[0]: "number" if nb else "text", names[1]: "number" if na else "text"})
    if details:
        issues.append(Issue(
            "type_changed", WARNING,
            f"{_plural(len(details), 'column')} changed between numbers and text",
            "A numeric feature that arrives as text is dropped or mis-encoded; the reverse breaks category encoders.",
            "Find the values that changed the type (units, separators, placeholders) and fix them at the source.",
            columns=[d["column"] for d in details], count=len(details), details=details,
        ))
    else:
        passed.append("No column changed between numbers and text")


def _check_missing_shift(cb, ca, shared, issues, passed, names, t):
    b, a = cb.df, ca.df
    details, worst, mask = [], WARNING, pd.Series(False, index=a.index)
    for c in shared:
        mb, ma = cb.missing(c), ca.missing(c)
        pb = 100.0 * mb.mean() if len(b) else 0.0
        pa = 100.0 * ma.mean() if len(a) else 0.0
        if pa - pb >= t["missing_shift_warn_pp"]:
            details.append({"column": c, names[0]: f"{pb:.1f}%", names[1]: f"{pa:.1f}%", "change": f"+{pa - pb:.1f} pts"})
            mask |= ma
            if pa - pb >= t["missing_shift_block_pp"]:
                worst = BLOCKING
    if details:
        issues.append(Issue(
            "missing_increased", worst,
            f"{_plural(len(details), 'column')} {'has' if len(details) == 1 else 'have'} many more empty cells than before",
            "A jump in empty cells usually means a broken source or join; imputation then fills the gap with invented values.",
            "Find where the values were lost before training on this file.",
            columns=[d["column"] for d in details], count=len(details), details=details, rows=_positions(mask),
        ))
    else:
        passed.append(f"No column gained {t['missing_shift_warn_pp']:g}+ points of empty cells")


def _check_numeric_shift(cb, ca, shared, issues, passed, names, mode, t):
    details = []
    for c in shared:
        if not (_is_numeric(cb, c) and _is_numeric(ca, c)):
            continue
        sb, sa = _num_stats(cb, c), _num_stats(ca, c)
        if sb is None or sa is None:
            continue
        (nb, mean_b, var_b, _, _), (na, mean_a, var_a, lo_a, hi_a) = sb, sa
        pooled = math.sqrt((var_b + var_a) / 2)
        diff = mean_a - mean_b
        if pooled == 0:
            if diff == 0:
                continue
            effect = math.inf
        else:
            effect = abs(diff) / pooled
        se = math.sqrt(var_b / nb + var_a / na)
        if effect >= t["mean_shift_warn_sd"] and (se == 0 or abs(diff) / se >= t["min_z"]):
            details.append({"column": c, f"mean ({names[0]})": round(mean_b, 4),
                            f"mean ({names[1]})": round(mean_a, 4),
                            "shift (std devs)": "∞" if math.isinf(effect) else round(effect, 2),
                            f"range ({names[1]})": f"{lo_a:g} to {hi_a:g}"})
    if details:
        details.sort(key=lambda d: -(math.inf if d["shift (std devs)"] == "∞" else d["shift (std devs)"]))
        why = ("The model learned one range of values and will now see another; predictions drift even though nothing errors."
               if mode == VERSION else
               "The test set does not look like the training set, so the test score will not predict real performance.")
        issues.append(Issue(
            "numeric_shift", WARNING,
            f"{_plural(len(details), 'numeric column')} shifted by {t['mean_shift_warn_sd']:g} standard deviations or more",
            why,
            "Check for unit changes (cm vs m), a new population or a time window change. In a split, shuffle or stratify." if mode == SPLIT
            else "Check for unit changes (cm vs m), a new population or a different time window.",
            columns=[d["column"] for d in details], count=len(details), details=details,
        ))
    else:
        passed.append(f"No numeric column shifted by {t['mean_shift_warn_sd']:g} standard deviations or more")


def _check_categories(cb, ca, shared, skip, issues, passed, names, t):
    new_rows = pd.Series(False, index=ca.df.index)
    new_details, share_details = [], []
    for c in shared:
        if c in skip or _is_numeric(cb, c) or not (_is_category(cb, c, t) and _is_category(ca, c, t)):
            continue
        kb, ka = cb.counts(c), ca.counts(c)
        new_vals = sorted(set(ka.index) - set(kb.index))
        gone_vals = sorted(set(kb.index) - set(ka.index))
        if new_vals or gone_vals:
            new_details.append({"column": c,
                                f"only in {names[1]}": ", ".join(map(str, new_vals[:5])) + (" …" if len(new_vals) > 5 else ""),
                                f"only in {names[0]}": ", ".join(map(str, gone_vals[:5])) + (" …" if len(gone_vals) > 5 else "")})
            if new_vals:
                new_rows |= ca.mask_for(c, new_vals)
        sb, sa = _shares(cb, c), _shares(ca, c)
        hit = _share_moved(sb, sa, int(kb.sum()), int(ka.sum()), t)
        if hit:
            v = hit[0]
            share_details.append({"column": c, "value": str(v), names[0]: f"{sb.get(v, 0):.1f}%",
                                  names[1]: f"{sa.get(v, 0):.1f}%"})
    if new_details:
        issues.append(Issue(
            "categories_changed", WARNING,
            f"{_plural(len(new_details), 'column')} {'has' if len(new_details) == 1 else 'have'} categories that appear in only one file",
            "An encoder fitted on the first file has no column for a new category: it errors, or maps the value to all-zeros.",
            "Map new values to known ones, or refit the encoder with handle_unknown='ignore' and retrain.",
            columns=[d["column"] for d in new_details], count=len(new_details), details=new_details,
            rows=_positions(new_rows),
            code="OneHotEncoder(handle_unknown='ignore')",
        ))
    else:
        passed.append("Both files use the same categories")
    if share_details:
        issues.append(Issue(
            "category_share_shift", WARNING,
            f"The mix of categories changed in {_plural(len(share_details), 'column')}",
            "A different mix of categories means a different population; a model's error rate moves with it.",
            "Confirm the change is real, not a filter or sampling artefact.",
            columns=[d["column"] for d in share_details], count=len(share_details), details=share_details,
        ))


def _check_target(b, a, target, mode, issues, passed, names, t):
    if not target or target not in b.columns or target not in a.columns:
        return
    lb = _text(b[target])[~_missing_mask(b[target])]
    la = _text(a[target])[~_missing_mask(a[target])]
    if lb.nunique() > MAX_CLASSES:
        return
    unseen = sorted(set(la.unique()) - set(lb.unique()))
    absent = sorted(set(lb.unique()) - set(la.unique()))
    if unseen:
        mask = _text(a[target]).isin(unseen).fillna(False).astype(bool)
        issues.append(Issue(
            "target_unseen_classes", BLOCKING if mode == SPLIT else WARNING,
            f"{_plural(len(unseen), 'target class', 'target classes')} in \"{names[1]}\" never appear in \"{names[0]}\"",
            "A model cannot predict a class it was never trained on; every one of these rows will be wrong."
            if mode == SPLIT else "The new version has labels the current model has never seen; it needs retraining.",
            "Use a stratified split." if mode == SPLIT else "Retrain, or check whether the labels were renamed.",
            columns=[target], count=int(mask.sum()), rows=_positions(mask),
            details=[{"class": v, "rows": int((la == v).sum())} for v in unseen[:30]],
            code="train_test_split(X, y, stratify=y, test_size=0.2, random_state=42)" if mode == SPLIT else "",
        ))
    if absent and mode == SPLIT:
        issues.append(Issue(
            "target_missing_classes", WARNING,
            f"{_plural(len(absent), 'class', 'classes')} from \"{names[0]}\" never appear in \"{names[1]}\"",
            "Performance on these classes is never measured.",
            "Use a stratified split, or collect test examples for them.",
            columns=[target], count=len(absent), details=[{"class": v} for v in absent[:30]],
            code="train_test_split(X, y, stratify=y, test_size=0.2, random_state=42)",
        ))
    if not unseen and not (absent and mode == SPLIT):
        passed.append("Both files have the same target classes")
    sb, sa = lb.value_counts(normalize=True) * 100, la.value_counts(normalize=True) * 100
    moved = sa.subtract(sb, fill_value=0)
    hit = _share_moved(sb, sa, len(lb), len(la), t)
    if hit:
        issues.append(Issue(
            "target_balance_shift", WARNING,
            f"The share of each target class changed by up to {abs(hit[1]):.0f} points",
            "A different class balance changes precision and recall; a threshold tuned on one file is wrong for the other.",
            "Use a stratified split." if mode == SPLIT else "Check whether the population or the labelling rule changed.",
            columns=[target], count=len(moved),
            details=[{"class": str(k), names[0]: f"{sb.get(k, 0):.1f}%", names[1]: f"{sa.get(k, 0):.1f}%"}
                     for k in moved.abs().sort_values(ascending=False).index[:15]],
        ))


def _check_overlap(b, a, id_col, target, time_col, issues, passed, names):
    shared = [c for c in b.columns if c in a.columns]
    if id_col and id_col in shared:
        kb = _text(b[id_col])[~_missing_mask(b[id_col])]
        ka = _text(a[id_col])
        common = set(kb) & set(ka.dropna())
        mask = ka.isin(common).fillna(False).astype(bool)
        basis = f"ID \"{id_col}\""
    else:
        feats = [c for c in shared if c not in (id_col, target, time_col)]
        if not feats:
            return
        hb, ha = _row_hashes(b, feats), _row_hashes(a, feats)
        mask = pd.Series(ha.isin(set(hb)).to_numpy(), index=a.index)
        basis = f"all {len(feats)} feature columns"
    n = int(mask.sum())
    if n:
        issues.append(Issue(
            "split_overlap", BLOCKING,
            f"{_plural(n, 'row')} in \"{names[1]}\" also {'appears' if n == 1 else 'appear'} in \"{names[0]}\" (matched on {basis})",
            "The model is tested on rows it trained on, so the test score is inflated and will not hold on new data.",
            "Remove these rows from one file, or deduplicate before splitting.",
            count=n, rows=_positions(mask),
            details=[{"shared_rows": n, "share_of_" + names[1]: _pct(n, len(a)), "matched_on": basis}],
            code="df = df.drop_duplicates()  # before train_test_split",
        ))
    else:
        passed.append(f"No rows shared between \"{names[0]}\" and \"{names[1]}\" (matched on {basis})")
    return mask


def _row_hashes(df: pd.DataFrame, cols, normalise: bool = False) -> pd.Series:
    """One 64-bit hash per row over `cols` (optionally after trimming spaces and lower-casing)."""
    sub_df = df[cols].astype(str)
    if normalise:
        sub_df = sub_df.apply(lambda s: s.str.strip().str.lower())
    return pd.util.hash_pandas_object(sub_df, index=False)


def _check_near_duplicates(b, a, feats, already, issues, passed, names, has_id):
    """
    Rows in `a` that equal a row of `b` on every feature once spaces and capitalisation are ignored,
    and that were not already reported as shared. Typical cause: the same record exported again
    under a new ID, or with "Paris " vs "paris".
    """
    # With a single feature, two different records can share its value by chance;
    # a copy is only recognisable when several features agree.
    if len(feats) < 2 or len(b) == 0 or len(a) == 0:
        return
    # A match only means "same record" if some feature is detailed (many distinct values).
    detailed = [c for c in feats if b[c].nunique() >= max(20, 0.2 * len(b))]
    if not detailed:
        return
    hb, ha = _row_hashes(b, feats, normalise=True), _row_hashes(a, feats, normalise=True)
    mask = pd.Series(ha.isin(set(hb)).to_numpy(), index=a.index) & ~already
    n = int(mask.sum())
    if n:
        how = "with a different ID" if has_id else "once spaces and capitalisation are ignored"
        issues.append(Issue(
            "split_near_duplicates", WARNING,
            f"{_plural(n, 'row')} in \"{names[1]}\" {'matches' if n == 1 else 'match'} a row of \"{names[0]}\" "
            f"on all {len(feats)} features {how}",
            "These are almost always the same record exported twice. The model sees the answer during training, "
            "so the test score is inflated.",
            "Deduplicate on the feature columns (trimmed, lower-cased) before splitting.",
            count=n, rows=_positions(mask),
            details=[{"matching_rows": n, "share_of_" + names[1]: _pct(n, len(a)),
                      "compared_columns": ", ".join(map(str, feats[:8])) + (" …" if len(feats) > 8 else "")}],
            code="key = df[features].apply(lambda s: s.astype(str).str.strip().str.lower())\n"
                 "df = df[~key.duplicated()]  # before train_test_split",
        ))
    else:
        passed.append(f"No near-duplicate rows between \"{names[0]}\" and \"{names[1]}\"")


def _check_groups(b, a, group_col, issues, passed, names):
    """The same group (customer, patient, device) must not appear on both sides of a split."""
    if not group_col or group_col not in b.columns or group_col not in a.columns:
        return
    gb = set(_text(b[group_col])[~_missing_mask(b[group_col])])
    ga = _text(a[group_col])
    mask = ga.isin(gb).fillna(False).astype(bool) & ~_missing_mask(a[group_col])
    shared = int(ga[mask].nunique())
    if shared:
        issues.append(Issue(
            "split_group_overlap", BLOCKING,
            f"{_plural(shared, 'group')} in \"{group_col}\" {'appears' if shared == 1 else 'appear'} in both "
            f"\"{names[0]}\" and \"{names[1]}\" ({_plural(int(mask.sum()), 'row')})",
            "Rows from the same group share hidden traits. The model learns the group, not the pattern, "
            "and the test score will not hold for new groups.",
            "Split by group so each group lands on one side only.",
            columns=[group_col], count=int(mask.sum()), rows=_positions(mask),
            details=[{"shared_groups": shared, "rows_in_" + names[1]: int(mask.sum()),
                      "examples": ", ".join(sorted(ga[mask].unique())[:6])}],
            code="from sklearn.model_selection import GroupShuffleSplit\n"
                 f"train_idx, test_idx = next(GroupShuffleSplit(test_size=0.2, random_state=42).split(X, y, groups=df['{group_col}']))",
        ))
    else:
        passed.append(f"No \"{group_col}\" group appears in both \"{names[0]}\" and \"{names[1]}\"")


def _check_independence(b, a, roles, skip, issues, passed, names):
    """All checks that one split must be independent of another."""
    id_col, target, time_col, group_col = (roles.get(k) for k in ("id", "target", "time", "group"))
    already = _check_overlap(b, a, id_col, target, time_col, issues, passed, names)
    if already is None:
        already = pd.Series(False, index=a.index)
    shared = [c for c in b.columns if c in a.columns]
    feats = [c for c in shared if c not in skip]
    _check_near_duplicates(b, a, feats, already, issues, passed, names, has_id=bool(id_col and id_col in shared))
    _check_groups(b, a, group_col, issues, passed, names)


def _check_time_order(b, a, time_col, issues, passed, names):
    if not time_col or time_col not in b.columns or time_col not in a.columns:
        return
    tb = pd.to_datetime(_text(b[time_col]), errors="coerce", format="mixed")
    ta = pd.to_datetime(_text(a[time_col]), errors="coerce", format="mixed")
    if tb.notna().sum() == 0 or ta.notna().sum() == 0:
        return
    cutoff = tb.max()
    early = (ta < cutoff).fillna(False).astype(bool)
    if early.any():
        issues.append(Issue(
            "split_time_overlap", WARNING,
            f"{_plural(int(early.sum()), 'row')} in \"{names[1]}\" {'is' if int(early.sum()) == 1 else 'are'} dated before the last row of \"{names[0]}\"",
            "If the model will predict the future, testing on the past lets it peek ahead: scores look better than they will be.",
            f"For forecasting, split by time: train before a cut-off date, test after (latest training date: {cutoff:%Y-%m-%d}).",
            columns=[time_col], count=int(early.sum()), rows=_positions(early),
        ))
    else:
        passed.append(f"Every row in \"{names[1]}\" is dated after \"{names[0]}\"")


# ------------------------------------------------------------------------------
# entry point
# ------------------------------------------------------------------------------
def run_version_checks(
    before: pd.DataFrame,
    after: pd.DataFrame,
    mode: str = VERSION,
    roles: Optional[Dict[str, Optional[str]]] = None,
    decimal_separator: str = ".",
    names: tuple = ("previous", "new"),
    thresholds: Optional[Dict[str, float]] = None,
    ignore_columns: tuple = (),
) -> CheckResult:
    """
    Compare two parsed files and return a verdict for the second one.
    `roles` uses the same keys as core.checks: target, id, time.
    """
    if mode not in (VERSION, SPLIT):
        raise ValueError(f"mode must be '{VERSION}' or '{SPLIT}'")
    unknown = set(thresholds or {}) - set(THRESHOLDS)
    if unknown:
        raise ValueError(f"Unknown threshold(s): {', '.join(sorted(unknown))}")
    t = {**THRESHOLDS, **(thresholds or {})}
    if ignore_columns:
        # Views without the ignored columns; the caller's frames are untouched.
        before = before.drop(columns=[c for c in ignore_columns if c in before.columns])
        after = after.drop(columns=[c for c in ignore_columns if c in after.columns])
    roles = dict(roles or {})
    for k in ("target", "id", "time", "group"):
        roles[k] = roles.get(k) if roles.get(k) in after.columns else None
    if mode != SPLIT:
        roles.pop("group", None)
    target, id_col, time_col = roles.get("target"), roles.get("id"), roles.get("time")
    shared = [c for c in before.columns if c in after.columns]
    skip = ({c for c in (id_col, target, time_col, roles.get("group")) if c}
            | {c for c in shared if ID_NAME_PATTERN.search(str(c))})

    issues: List[Issue] = []
    passed: List[str] = []
    _check_columns(before, after, mode, issues, passed, names)
    _check_rows(before, after, mode, issues, passed, names, t)
    if len(before) and len(after):
        # Each column is read once per file; every check below shares the cached results.
        cb, ca = _Columns(before, decimal_separator), _Columns(after, decimal_separator)
        feat_shared = [c for c in shared if c not in (id_col, time_col)]
        _check_types(cb, ca, feat_shared, issues, passed, names)
        if mode == VERSION:
            _check_missing_shift(cb, ca, feat_shared, issues, passed, names, t)
        _check_numeric_shift(cb, ca, [c for c in feat_shared if c != target and c not in skip],
                             issues, passed, names, mode, t)
        _check_categories(cb, ca, shared, skip, issues, passed, names, t)
        _check_target(before, after, target, mode, issues, passed, names, t)
        if mode == SPLIT:
            _check_independence(before, after, roles, skip, issues, passed, names)
            _check_time_order(before, after, time_col, issues, passed, names)

    for i in issues:
        i.source = i.source or names[1]
    return _combine(issues, passed, roles, len(after), len(after.columns))


def _combine(issues: List[Issue], passed: List[str], roles, n_rows: int, n_cols: int) -> CheckResult:
    issues.sort(key=lambda i: (SEVERITY_ORDER[i.severity], -i.count))
    if any(i.severity == BLOCKING for i in issues):
        verdict = NOT_READY
    elif any(i.severity == WARNING for i in issues):
        verdict = READY_WITH_WARNINGS
    else:
        verdict = READY
    return CheckResult(verdict, issues, passed, roles, n_rows, n_cols)


def run_split_checks(
    train: pd.DataFrame,
    test: pd.DataFrame,
    validation: Optional[pd.DataFrame] = None,
    roles: Optional[Dict[str, Optional[str]]] = None,
    decimal_separator: str = ".",
    names: tuple = ("train", "test", "validation"),
    thresholds: Optional[Dict[str, float]] = None,
    ignore_columns: tuple = (),
) -> CheckResult:
    """
    Train/test checks, plus train/validation and validation/test when a validation set is given.
    Every pair is checked for shared rows; validation and test are each compared with training.
    Each issue's `source` names the file its example rows come from.
    """
    kw = dict(decimal_separator=decimal_separator, thresholds=thresholds, ignore_columns=ignore_columns)
    n_train, n_test, n_val = names
    main = run_version_checks(train, test, SPLIT, roles, names=(n_train, n_test), **kw)
    if validation is None:
        return main
    issues, passed = list(main.issues), list(main.passed)
    vs_train = run_version_checks(train, validation, SPLIT, roles, names=(n_train, n_val), **kw)
    issues += vs_train.issues
    passed += [p for p in vs_train.passed if p not in passed]

    # validation vs test: only independence matters here (both are compared with training above).
    v = validation.drop(columns=[c for c in ignore_columns if c in validation.columns]) if ignore_columns else validation
    t = test.drop(columns=[c for c in ignore_columns if c in test.columns]) if ignore_columns else test
    r = main.roles
    vt_shared = [c for c in v.columns if c in t.columns]
    vt_skip = ({c for c in (r.get("id"), r.get("target"), r.get("time"), r.get("group")) if c}
               | {c for c in vt_shared if ID_NAME_PATTERN.search(str(c))})
    vt_issues: List[Issue] = []
    _check_independence(v, t, r, vt_skip, vt_issues, passed, (n_val, n_test))
    for i in vt_issues:
        i.source = n_test
    issues += vt_issues
    return _combine(issues, passed, main.roles, main.n_rows, main.n_cols)
