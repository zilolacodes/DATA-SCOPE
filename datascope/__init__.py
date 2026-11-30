"""
DATA-SCOPE Python API: the app's readiness checks, for notebooks and pipelines.

    import datascope

    r = datascope.check("train.csv", target="churned")
    r                                   # in Jupyter: verdict and findings, formatted
    r.verdict                           # "Ready" | "Ready with warnings" | "Not ready"
    r.issues                            # list of findings (title, why, fix, columns, rows, ...)
    r.signal                            # per-feature signal toward the target
    r.save_report("report.html")        # or .json
    r.save_fix_script("fix.py")         # pandas script that writes a cleaned copy

    datascope.check(df, rules=[{"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"}])

    datascope.compare("approved.parquet", "new.parquet", id="customer_id")
    datascope.split(train_df, test_df, validation=val_df, target="y", id="id", group="household")

    r.raise_if_not_ready()              # in a training script: stop on a blocking finding

Inputs may be file paths (CSV, Parquet, Excel) or pandas DataFrames. A DataFrame is
converted to the same text view the app checks; neither files nor DataFrames are modified.
Column roles that are not given are guessed, as in the app (guess=False to turn that off).
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

import pandas as pd

from core.checks import BLOCKING, INFO, NOT_READY, READY, READY_WITH_WARNINGS, WARNING, CheckResult, infer_roles, run_checks
from core import history
from core.column_rules import apply_rules, validate as validate_rules
from core.plugins import apply_custom_checks, finding
from core.splitter import SplitError, make_split as _make_split
from core.dataset_card import build_dataset_card
from core.feature_signal import feature_signal
from core.profiling import get_column_quality_profile
from core.fix_script import build_fix_script
from core.parsing import _as_raw_text, parse_csv_file
from core.readiness_report import APP_VERSION, build_pair_record, build_record, to_html, to_json
from core.version_checks import SPLIT, THRESHOLDS, VERSION, run_split_checks, run_version_checks

__version__ = APP_VERSION
__all__ = ["check", "compare", "split", "make_split", "read", "finding", "Result", "DataNotReady", "SplitError",
           "READY", "READY_WITH_WARNINGS", "NOT_READY", "__version__"]

Data = Union[str, Path, pd.DataFrame]


class DataNotReady(Exception):
    """Raised by Result.raise_if_not_ready(); carries the Result."""

    def __init__(self, result: "Result"):
        self.result = result
        lines = [f"{result.verdict}: " + ", ".join(
            f"{n} {k}" for k, n in result.counts.items() if n)]
        lines += [f"  [{i.severity}] {i.title}" for i in result.issues if i.severity != INFO]
        super().__init__("\n".join(lines))


# ------------------------------------------------------------------------------
# loading
# ------------------------------------------------------------------------------
@dataclass
class _Source:
    name: str
    raw: bytes
    df: pd.DataFrame
    delimiter: Optional[str]
    encoding: Optional[str]


def _load(data: Data, delimiter: str = "auto", label: str = "data") -> _Source:
    if isinstance(data, pd.DataFrame):
        df = _as_raw_text(data)
        raw = df.to_csv(index=False).encode("utf-8")   # fingerprint of the content that was checked
        return _Source(f"<{label} DataFrame>", raw, df, ",", "dataframe")
    path = Path(data)
    if not path.is_file():
        raise FileNotFoundError(f"{path}: file not found")
    raw = path.read_bytes()
    res = parse_csv_file(raw, delimiter=delimiter, filename=path.name)
    if res.error or res.df is None:
        raise ValueError(f"{path}: {res.error or 'could not be read'}")
    return _Source(path.name, raw, res.df, res.delimiter, res.encoding)


def read(path: Union[str, Path], delimiter: str = "auto") -> pd.DataFrame:
    """Read a CSV, Parquet or Excel file exactly as DATA-SCOPE sees it: every cell as text."""
    return _load(path, delimiter).df


def _roles(df: pd.DataFrame, given: Dict[str, Optional[str]], guess: bool, decimal: str) -> Dict[str, Optional[str]]:
    guessed = infer_roles(df, decimal) if guess else {}
    roles = {}
    for k, v in given.items():
        if v is not None and v not in df.columns:
            raise KeyError(f"{k} column {v!r} is not in the data")
        roles[k] = v if v is not None else guessed.get(k)
    return roles


def _drop(df: pd.DataFrame, ignore: Sequence[str]) -> pd.DataFrame:
    return df.drop(columns=[c for c in ignore if c in df.columns]) if ignore else df


# ------------------------------------------------------------------------------
# result
# ------------------------------------------------------------------------------
_COLOR = {READY: "#067647", READY_WITH_WARNINGS: "#B54708", NOT_READY: "#B42318"}
_SEV = {BLOCKING: ("Blocking", "#B42318"), WARNING: ("Warning", "#B54708"), INFO: ("Note", "#475467")}


@dataclass
class Result:
    kind: str                                   # "check" | "new version" | "train/test split" | ...
    raw: CheckResult
    record: dict
    signal: List[dict] = field(default_factory=list)
    _fix: Optional[str] = None
    _card: Optional[str] = None

    # -- the essentials -----------------------------------------------------------
    @property
    def verdict(self) -> str:
        return self.raw.verdict

    @property
    def ok(self) -> bool:
        """True unless a blocking finding exists."""
        return self.raw.verdict != NOT_READY

    @property
    def issues(self):
        return self.raw.issues

    @property
    def passed(self) -> List[str]:
        return self.raw.passed

    @property
    def roles(self) -> Dict[str, Optional[str]]:
        return self.raw.roles

    @property
    def counts(self) -> Dict[str, int]:
        return self.raw.counts

    def issues_frame(self) -> pd.DataFrame:
        """Findings as a DataFrame, for filtering in a notebook."""
        return pd.DataFrame([{"severity": i.severity, "check": i.check, "title": i.title,
                              "columns": ", ".join(map(str, i.columns)), "count": i.count,
                              "file": i.source, "fix": i.fix} for i in self.issues])

    def raise_if_not_ready(self, allow_warnings: bool = True) -> "Result":
        """Raise DataNotReady on a blocking finding (or on any warning with allow_warnings=False)."""
        if self.verdict == NOT_READY or (not allow_warnings and self.verdict == READY_WITH_WARNINGS):
            raise DataNotReady(self)
        return self

    # -- outputs ------------------------------------------------------------------
    def to_dict(self) -> dict:
        return self.record

    def save_report(self, path: Union[str, Path]) -> Path:
        """Write the report: .html (readable) or .json (machine-readable)."""
        path = Path(path)
        if path.suffix.lower() == ".json":
            path.write_bytes(to_json(self.record))
        elif path.suffix.lower() in (".html", ".htm"):
            path.write_bytes(to_html(self.record))
        else:
            raise ValueError("Report path must end in .html or .json")
        return path

    def fix_script(self) -> str:
        if self._fix is None:
            raise ValueError("A fix script is only available for check(); compare/split findings are about two files.")
        return self._fix

    def save_to_history(self, directory: Optional[Union[str, Path]] = None) -> Path:
        """check() only: store a summary of this run (no data values) in the local history."""
        if self.kind != "check":
            raise ValueError("History is kept for single-dataset checks.")
        f = self.record["file"]
        entry = history.make_entry(self.raw, f["name"], f["sha256"], f["bytes"])
        return history.save(entry, Path(directory) if directory else None)

    def history(self, directory: Optional[Union[str, Path]] = None) -> List[dict]:
        """Saved runs of this dataset, oldest first."""
        return history.load(self.record["file"]["name"], Path(directory) if directory else None)

    def dataset_card(self) -> str:
        """check() only: the Markdown dataset card (no row-level data)."""
        if self._card is None:
            raise ValueError("A dataset card is only available for check().")
        return self._card

    def save_dataset_card(self, path: Union[str, Path]) -> Path:
        path = Path(path)
        path.write_text(self.dataset_card(), encoding="utf-8")
        return path

    def save_fix_script(self, path: Union[str, Path]) -> Path:
        path = Path(path)
        path.write_text(self.fix_script(), encoding="utf-8")
        return path

    # -- display ------------------------------------------------------------------
    def __repr__(self) -> str:
        c = self.counts
        head = (f"<DATA-SCOPE {self.kind}: {self.verdict} ({c[BLOCKING]} blocking, {c[WARNING]} warnings, "
                f"{c[INFO]} notes, {len(self.passed)} passed)>")
        body = [f"  [{_SEV[i.severity][0]}] {i.title}" for i in self.issues]
        return "\n".join([head] + body)

    def _repr_html_(self) -> str:
        c = self.counts
        rows = "".join(
            f"<tr><td style='color:{_SEV[i.severity][1]};font-weight:600'>{_SEV[i.severity][0]}</td>"
            f"<td>{html.escape(i.title)}</td><td style='color:#475467'>{html.escape(i.fix)}</td></tr>"
            for i in self.issues)
        table = (f"<table style='border-collapse:collapse;margin-top:6px'>{rows}</table>" if rows
                 else "<div>No problems found.</div>")
        return (f"<div style='font-family:system-ui,sans-serif;font-size:13px'>"
                f"<div style='font-size:16px;font-weight:700;color:{_COLOR[self.verdict]}'>{self.verdict}</div>"
                f"<div style='color:#475467'>DATA-SCOPE {html.escape(self.kind)} · {c[BLOCKING]} blocking · "
                f"{c[WARNING]} warnings · {c[INFO]} notes · {len(self.passed)} checks passed</div>{table}</div>")


# ------------------------------------------------------------------------------
# entry points
# ------------------------------------------------------------------------------
def check(data: Data, target: Optional[str] = None, id: Optional[str] = None, time: Optional[str] = None,
          ignore: Sequence[str] = (), rules: Optional[List[dict]] = None, decimal: str = ".",
          delimiter: str = "auto", guess: bool = True, custom_checks: Optional[Union[str, Path]] = None) -> Result:
    """
    Readiness check of one dataset (the app's 'Check a dataset').
    `rules`: column rules, e.g. [{"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"}].
    `custom_checks`: folder of Python checks (default: custom_checks/ next to app.py, if it exists).
    """
    src = _load(data, delimiter)
    df = _drop(src.df, ignore)
    roles = _roles(df, {"target": target, "id": id, "time": time}, guess, decimal)
    rules = validate_rules(rules or [])
    result = apply_rules(run_checks(df, roles, decimal), df, rules, decimal)
    result = apply_custom_checks(result, df, Path(custom_checks) if custom_checks else None)
    signal = feature_signal(df, result.roles, decimal)
    record = build_record(result, src.name, src.raw, src.delimiter or ",", src.encoding or "unknown", decimal,
                          ignored=list(ignore), signal=signal, rules=rules)
    card = build_dataset_card(result, df, {"name": src.name, "sha256": record["file"]["sha256"],
                                           "bytes": len(src.raw), "read_as": record["settings"]["delimiter"]},
                              get_column_quality_profile(df, decimal), signal, APP_VERSION,
                              ignored=list(ignore), rules=rules)
    fix = build_fix_script(result, src.name, src.delimiter,
                           None if src.encoding == "dataframe" else src.encoding,
                           record["file"]["sha256"], APP_VERSION, ignored=list(ignore))
    return Result("check", result, record, signal, fix, card)


def compare(previous: Data, new: Data, target: Optional[str] = None, id: Optional[str] = None,
            time: Optional[str] = None, ignore: Sequence[str] = (), thresholds: Optional[Dict[str, float]] = None,
            decimal: str = ".", delimiter: str = "auto", guess: bool = True) -> Result:
    """Is the new version safe to use instead of the previous one?"""
    a, b = _load(previous, delimiter, "previous"), _load(new, delimiter, "new")
    roles = _roles(_drop(b.df, ignore), {"target": target, "id": id, "time": time}, guess, decimal)
    names = (_stem(a.name, "previous"), _stem(b.name, "new"))
    result = run_version_checks(a.df, b.df, VERSION, roles, decimal, names=names,
                                thresholds=thresholds, ignore_columns=tuple(ignore))
    record = build_pair_record(result, VERSION, a.name, a.raw, b.name, b.raw, len(a.df), len(a.df.columns),
                               a.delimiter or ",", (a.encoding, b.encoding), decimal,
                               thresholds={**THRESHOLDS, **(thresholds or {})}, ignored=list(ignore))
    return Result("new version", result, record)


def split(train: Data, test: Data, validation: Optional[Data] = None, target: Optional[str] = None,
          id: Optional[str] = None, time: Optional[str] = None, group: Optional[str] = None,
          ignore: Sequence[str] = (), thresholds: Optional[Dict[str, float]] = None,
          decimal: str = ".", delimiter: str = "auto", guess: bool = True) -> Result:
    """Is the test (and validation) set independent of, and comparable to, the training set?"""
    tr, te = _load(train, delimiter, "train"), _load(test, delimiter, "test")
    va = _load(validation, delimiter, "validation") if validation is not None else None
    roles = _roles(_drop(te.df, ignore), {"target": target, "id": id, "time": time, "group": group}, guess, decimal)
    names = (_stem(tr.name, "train"), _stem(te.name, "test"), _stem(va.name, "validation") if va else "validation")
    result = run_split_checks(tr.df, te.df, va.df if va else None, roles, decimal, names=names,
                              thresholds=thresholds, ignore_columns=tuple(ignore))
    validation_info = ({"name": va.name, "raw": va.raw, "rows": len(va.df), "columns": len(va.df.columns),
                        "encoding": va.encoding} if va else None)
    record = build_pair_record(result, SPLIT, tr.name, tr.raw, te.name, te.raw, len(tr.df), len(tr.df.columns),
                               tr.delimiter or ",", (tr.encoding, te.encoding), decimal,
                               thresholds={**THRESHOLDS, **(thresholds or {})}, ignored=list(ignore),
                               validation=validation_info)
    return Result("train/validation/test split" if va else "train/test split", result, record)


def _stem(name: str, fallback: str) -> str:
    return fallback if name.startswith("<") else name.rsplit(".", 1)[0]


def make_split(data: Data, method: str = "random", test_size: float = 0.2, val_size: float = 0.0,
               target: Optional[str] = None, id: Optional[str] = None, time: Optional[str] = None,
               group: Optional[str] = None, seed: int = 42, delimiter: str = "auto", guess: bool = True):
    """
    Make a leak-free split and check it. Returns (parts, Result): parts is a dict of DataFrames
    ("train", optionally "validation", "test"), Result the split check on them.

        parts, check = datascope.make_split(df, "group", group="household", target="churned")
        check.raise_if_not_ready()
    """
    src = _load(data, delimiter)
    roles = _roles(src.df, {"target": target, "id": id, "time": time}, guess, ".")
    res = _make_split(src.df, method, test_size, val_size, target=roles["target"], group=group,
                      time=roles["time"], seed=seed, id_col=roles["id"])
    p = res.parts
    check = split(p["train"], p["test"], validation=p.get("validation"), target=roles["target"], id=roles["id"],
                  time=roles["time"], group=group, guess=False)
    return p, check
