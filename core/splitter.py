"""
Make a train / (validation) / test split that passes DATA-SCOPE's own split checks.

Methods
  random  Rows shuffled with a fixed seed. If a target is set and has at most 50
          classes, the split is stratified: every class keeps the same share in
          each part (classes too small to split stay in training and are reported).
  group   Whole groups (customer, patient, device) go to one part only, so no group
          appears on both sides.
  time    Rows sorted by the time column; the latest rows become the test set (and
          the ones before them the validation set). Rows whose date cannot be read
          are left out and reported.

The source DataFrame is never modified; the parts are new DataFrames holding the
same text values, in the original column order. The same seed always gives the
same split.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from core.checks import MAX_CLASSES, _missing_mask, _text

METHODS = ("random", "group", "time")


class SplitError(ValueError):
    pass


@dataclass
class SplitResult:
    parts: Dict[str, pd.DataFrame]              # "train", optionally "validation", "test"
    method: str
    seed: int
    stratified: bool = False
    notes: List[str] = field(default_factory=list)
    left_out: int = 0                           # rows in no part (unreadable dates)
    positions: Dict[str, np.ndarray] = field(default_factory=dict, repr=False)

    def sizes(self) -> Dict[str, int]:
        return {k: len(v) for k, v in self.parts.items()}

    def summary(self) -> Dict:
        return {"method": self.method, "seed": self.seed, "stratified": self.stratified,
                "rows": self.sizes(), "left_out": self.left_out, "notes": list(self.notes)}


def _check_sizes(test_size: float, val_size: float) -> None:
    if not 0 < test_size < 1:
        raise SplitError("Test size must be between 0 and 1, e.g. 0.2 for 20%.")
    if not 0 <= val_size < 1:
        raise SplitError("Validation size must be between 0 and 1 (0 for none).")
    if test_size + val_size >= 0.9:
        raise SplitError("Test and validation together must leave at least 10% for training.")


def _cut(order: np.ndarray, test_size: float, val_size: float):
    """Split an ordered array of row positions into (train, validation, test)."""
    n = len(order)
    n_test = int(round(n * test_size))
    n_val = int(round(n * val_size))
    test = order[n - n_test:] if n_test else order[:0]
    val = order[n - n_test - n_val:n - n_test] if n_val else order[:0]
    train = order[:n - n_test - n_val]
    return train, val, test


def make_split(df: pd.DataFrame, method: str = "random", test_size: float = 0.2, val_size: float = 0.0,
               target: Optional[str] = None, group: Optional[str] = None, time: Optional[str] = None,
               seed: int = 42, id_col: Optional[str] = None) -> SplitResult:
    """
    Copies stay together: rows that are exact duplicates (or share `id_col`) always land in
    the same part, so the split cannot leak a record into both sides. The split is decided on
    the first row of each such set; the copies follow it.
    """
    if id_col is not None and id_col not in df.columns:
        raise SplitError(f"The ID column {id_col!r} is not in the file.")
    if id_col is not None:
        key = _text(df[id_col]).fillna("").to_numpy()
        blank = (pd.Series(key).str.strip() == "").to_numpy()
        key = np.where(blank, np.arange(len(df)).astype(str) + "\x00row", key)  # blank IDs: not grouped
        codes = pd.factorize(pd.Series(key))[0]
    else:
        codes = pd.factorize(pd.util.hash_pandas_object(df, index=False))[0]
    first = np.unique(codes, return_index=True)[1]
    if len(first) == len(df):
        return _make_split(df, method, test_size, val_size, target, group, time, seed)
    base = df.iloc[np.sort(first)]
    res = _make_split(base.reset_index(drop=True), method, test_size, val_size, target, group, time, seed,
                      positions=np.sort(first))
    # each first row's part -> all rows with the same key
    part_of_key = {}
    for name, pos in res.positions.items():
        for p in pos:
            part_of_key[codes[p]] = name
    parts = {}
    for name in res.parts:
        rows = np.flatnonzero(np.array([part_of_key.get(c) == name for c in codes]))
        parts[name] = df.iloc[rows].reset_index(drop=True)
    copies = len(df) - len(first)
    what = f"share an ID in \"{id_col}\"" if id_col else "are exact duplicates"
    res.notes.insert(0, f"{copies:,} rows {what} of an earlier row; each set was kept in one part.")
    res.parts = parts
    res.left_out = len(df) - sum(len(v) for v in parts.values())
    return res


def _make_split(df: pd.DataFrame, method: str, test_size: float, val_size: float,
                target: Optional[str], group: Optional[str], time: Optional[str], seed: int,
                positions: Optional[np.ndarray] = None) -> SplitResult:
    if method not in METHODS:
        raise SplitError(f"Method must be one of: {', '.join(METHODS)}.")
    _check_sizes(test_size, val_size)
    for name, col in (("target", target), ("group", group), ("time", time)):
        if col is not None and col not in df.columns:
            raise SplitError(f"The {name} column {col!r} is not in the file.")
    if len(df) < 10:
        raise SplitError("At least 10 rows are needed to make a split.")

    rng = np.random.default_rng(seed)
    notes: List[str] = []
    stratified = False
    left_out = 0
    train_idx, val_idx, test_idx = [], [], []

    if method == "random":
        labels = None
        if target is not None:
            present = df[target][~_missing_mask(df[target])]
            if 1 < present.nunique() <= MAX_CLASSES:
                labels = _text(df[target]).fillna("")
        if labels is None:
            order = rng.permutation(len(df))
            tr, va, te = _cut(order, test_size, val_size)
            train_idx, val_idx, test_idx = [tr], [va], [te]
            if target is not None:
                notes.append("Not stratified: the target has more than 50 values or only one.")
        else:
            stratified = True
            codes, classes = pd.factorize(labels)
            for c, cls in enumerate(classes):
                rows = np.flatnonzero(codes == c)
                if len(rows) < 3:
                    train_idx.append(rows)
                    label = repr(cls) if cls != "" else "(empty)"
                    notes.append(f"Class {label} has only {len(rows)} row(s): kept in training.")
                    continue
                order = rng.permutation(rows)
                tr, va, te = _cut(order, test_size, val_size)
                if len(te) == 0:                      # make sure every class is represented when possible
                    tr, te = order[:-1], order[-1:]
                train_idx.append(tr); val_idx.append(va); test_idx.append(te)

    elif method == "group":
        if group is None:
            raise SplitError("Choose a group column (e.g. customer or patient) for a group split.")
        keys = _text(df[group]).fillna("")
        if (keys.str.strip() == "").any():
            raise SplitError(f"{int((keys.str.strip() == '').sum())} rows have no value in \"{group}\": "
                             "every row needs a group for a group split.")
        codes, uniq = pd.factorize(keys)
        if len(uniq) < 3:
            raise SplitError(f"\"{group}\" has only {len(uniq)} groups; a group split needs at least 3.")
        counts = np.bincount(codes)
        order = rng.permutation(len(uniq))
        n = len(df)
        target_test, target_val = n * test_size, n * val_size
        part = np.zeros(len(uniq), dtype=np.int8)   # 0 train, 1 validation, 2 test
        filled_test = filled_val = 0
        for g in order:                             # fill test, then validation, by whole groups
            if filled_test < target_test:
                part[g] = 2; filled_test += counts[g]
            elif filled_val < target_val:
                part[g] = 1; filled_val += counts[g]
        row_part = part[codes]
        train_idx = [np.flatnonzero(row_part == 0)]
        val_idx = [np.flatnonzero(row_part == 1)]
        test_idx = [np.flatnonzero(row_part == 2)]
        notes.append(f"{len(uniq):,} groups: {int((part == 0).sum()):,} in training, "
                     f"{int((part == 1).sum()):,} in validation, {int((part == 2).sum()):,} in test.")

    else:  # time
        if time is None:
            raise SplitError("Choose a time column for a time split.")
        when = pd.to_datetime(_text(df[time]), errors="coerce", format="mixed")
        ok = when.notna().to_numpy()
        left_out = int((~ok).sum())
        if left_out:
            notes.append(f"{left_out:,} rows have no readable date in \"{time}\" and are in no part.")
        rows = np.flatnonzero(ok)
        if len(rows) < 10:
            raise SplitError(f"Fewer than 10 rows have a readable date in \"{time}\".")
        order = rows[np.argsort(when.to_numpy()[rows], kind="stable")]
        tr, va, te = _cut(order, test_size, val_size)
        train_idx, val_idx, test_idx = [tr], [va], [te]
        cut = when.iloc[te[0]] if len(te) else None
        if cut is not None:
            notes.append(f"Test set starts at {cut:%Y-%m-%d}; training ends at {when.iloc[tr[-1]]:%Y-%m-%d}.")
        if len(te) and len(tr) and when.iloc[te[0]] == when.iloc[tr[-1]]:
            notes.append("The cut-off date has rows on both sides; they share a timestamp, not a record.")

    def idx(chunks):
        return np.sort(np.concatenate(chunks)) if chunks and sum(len(c) for c in chunks) else np.array([], dtype=int)

    chosen = {"train": idx(train_idx)}
    if val_size > 0:
        chosen["validation"] = idx(val_idx)
    chosen["test"] = idx(test_idx)
    parts = {name: df.iloc[ix].reset_index(drop=True) for name, ix in chosen.items()}
    for name, part_df in parts.items():
        if len(part_df) == 0:
            raise SplitError(f"The {name} set would be empty; use a larger file or different sizes.")
    result = SplitResult(parts, method, seed, stratified, notes, left_out)
    # positions in the caller's frame (used to keep copies together)
    result.positions = {name: (positions[ix] if positions is not None else ix) for name, ix in chosen.items()}
    return result


def export_zip(result: SplitResult, source_name: str, source_sha256: str, check=None,
               fmt: str = "csv") -> bytes:
    """
    A zip with one file per part (CSV, or Parquet when the source was Parquet) and
    split_report.json: method, seed, sizes, notes, the source's SHA-256 and the
    outcome of the split checks run on the parts.
    """
    import io
    import json
    import zipfile
    from datetime import datetime, timezone

    stem = source_name.rsplit(".", 1)[0]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, part in result.parts.items():
            if fmt == "parquet":
                b = io.BytesIO()
                part.to_parquet(b, index=False)
                z.writestr(f"{stem}_{name}.parquet", b.getvalue())
            else:
                z.writestr(f"{stem}_{name}.csv", part.to_csv(index=False).encode("utf-8-sig"))
        report = {
            "report": "DATA-SCOPE split",
            "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": {"name": source_name, "sha256": source_sha256},
            **result.summary(),
        }
        if check is not None:
            report["check"] = {"verdict": check.verdict, "counts": check.counts,
                               "issues": [{"severity": i.severity, "check": i.check, "title": i.title,
                                           "file": i.source} for i in check.issues]}
        z.writestr("split_report.json", json.dumps(report, indent=2, ensure_ascii=False))
    return buf.getvalue()
