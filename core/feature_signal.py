"""
Feature signal: how much each column tells you about the target.

Score = mutual information between the feature and the target, divided by the
target's entropy: the share of the target's uncertainty the feature removes on
its own (0 = nothing, 1 = determines it completely). Bias from many distinct
values is corrected (Miller-Madow), so a column does not look informative just
because it has many values.

Numbers are grouped into up to 10 equal-count bins; text keeps its 49 most common
values (the rest become "other"); empty cells are their own group, because
"missing" can itself carry signal. A numeric target with more than 50 distinct
values is binned the same way. The DataFrame is never modified.

This is a screening tool for single columns. It does not see interactions between
columns, and a high score is a prompt to check for leakage, not proof of it.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from core.checks import MAX_CLASSES, _Columns

BINS = 10
MAX_LEVELS = 50
NEAR_PERFECT = 0.9
STRONG = 0.10
MODERATE = 0.02

LABELS = [
    (NEAR_PERFECT, "Near-perfect: check for leakage"),
    (STRONG, "Strong"),
    (MODERATE, "Moderate"),
    (0.0, "Little or none"),
]


def _codes(cols: _Columns, col):
    """
    Integer group per row and the kind of grouping used. Values are parsed once per
    distinct value (via the shared column cache), then mapped back to the rows.
    """
    s = cols.df[col]
    miss = cols.missing(col).to_numpy()
    if cols.share(col) >= 0.95:
        x = cols.text(col).map(cols.num_of_values(col)).to_numpy(dtype=float, na_value=np.nan)
        ok = ~np.isnan(x) & ~miss
        codes = np.full(len(s), -1, dtype=np.int64)
        if ok.sum() > 1 and np.unique(x[ok]).size > 1:
            if np.unique(x[ok]).size <= BINS:
                _, codes_ok = np.unique(x[ok], return_inverse=True)
            else:
                codes_ok = pd.qcut(x[ok], BINS, labels=False, duplicates="drop")
            codes[ok] = np.asarray(codes_ok, dtype=np.int64)
        else:
            codes[ok] = 0
        kind = "number"
    else:
        t = cols.text(col).fillna("")
        top = cols.counts(col).index[: MAX_LEVELS - 1]
        mapped = pd.Series(np.where(t.isin(top), t, "\x00other"), index=s.index)
        codes = pd.factorize(mapped)[0].astype(np.int64)
        kind = "text"
    codes = np.where(miss, codes.max(initial=0) + 1, codes)     # empty cells: their own group
    return codes, kind


def _entropy(counts: np.ndarray) -> float:
    p = counts[counts > 0] / counts.sum()
    return float(-(p * np.log(p)).sum())


def _score(x: np.ndarray, y: np.ndarray) -> float:
    n = len(x)
    _, xi = np.unique(x, return_inverse=True)
    _, yi = np.unique(y, return_inverse=True)
    kx, ky = xi.max() + 1, yi.max() + 1
    joint = np.bincount(xi * ky + yi, minlength=kx * ky).reshape(kx, ky).astype(float)
    hy = _entropy(joint.sum(axis=0))
    if hy == 0:
        return 0.0
    mi = _entropy(joint.sum(axis=1)) + hy - _entropy(joint.ravel())
    nonzero_x = int((joint.sum(axis=1) > 0).sum())
    nonzero_y = int((joint.sum(axis=0) > 0).sum())
    mi -= (nonzero_x - 1) * (nonzero_y - 1) / (2 * n)          # Miller-Madow bias correction
    return float(min(max(mi / hy, 0.0), 1.0))


def label_for(score: float) -> str:
    for threshold, label in LABELS:
        if score >= threshold:
            return label
    return LABELS[-1][1]


def feature_signal(df: pd.DataFrame, roles: Dict[str, Optional[str]],
                   decimal_separator: str = ".") -> List[Dict]:
    """
    One row per feature, strongest first:
    {"column", "kind", "score", "signal", "empty_share"}.
    Empty list when there is no usable target. ID, time and target columns are excluded.
    """
    target = roles.get("target")
    if not target or target not in df.columns or len(df) < 10:
        return []
    full = _Columns(df, decimal_separator)
    labelled = ~full.missing(target).to_numpy()
    if labelled.sum() < 10:
        return []
    lab = df[labelled] if not labelled.all() else df
    cols = _Columns(lab, decimal_separator) if lab is not df else full
    if len(cols.counts(target)) > MAX_CLASSES:
        y, _ = _codes(cols, target)
    else:
        y = pd.factorize(cols.text(target))[0]
    if np.unique(y).size < 2:
        return []

    skip = {target, roles.get("id"), roles.get("time"), roles.get("group")}
    rows = []
    for col in df.columns:
        if col in skip:
            continue
        counts = cols.counts(col)
        present = int(counts.sum())
        # Unique per row (IDs, names, free text): any score would be memorisation, not signal.
        if present >= 20 and len(counts) >= 0.95 * present and cols.share(col) < 0.95:
            continue
        x, kind = _codes(cols, col)
        score = _score(x, y)
        rows.append({
            "column": str(col),
            "kind": kind,
            "score": round(score, 4),
            "signal": label_for(score),
            "empty_share": round(float(full.missing(col).mean()), 4),
        })
    rows.sort(key=lambda r: -r["score"])
    return rows
