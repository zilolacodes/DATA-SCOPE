"""
Python custom checks, for rules a table of column rules cannot express.

Put .py files in a folder named custom_checks next to app.py (or point
DATASCOPE_CHECKS_DIR at another folder). Each file defines:

    TITLE = "Order totals add up"            # optional, shown in the app

    def check(df, roles):
        # df: every cell as text, exactly as in the file (never modify it)
        # roles: {"target": ..., "id": ..., "time": ...}
        total = pd.to_numeric(df["total"], errors="coerce")
        parts = pd.to_numeric(df["subtotal"], errors="coerce") + pd.to_numeric(df["tax"], errors="coerce")
        bad = (total - parts).abs() > 0.01
        return [finding("Totals do not add up", rows=bad, severity="blocking",
                        why="The model learns from inconsistent amounts.",
                        fix="Recompute totals at the source.", columns=["total"])]

`finding` is passed in as a helper (from core.plugins import finding). Return a list
(empty when everything is fine). Nothing runs unless the folder exists, files whose name
starts with "_" are skipped, and a check that raises an error becomes a warning in the
results instead of stopping the app.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from core.checks import BLOCKING, INFO, WARNING, CheckResult, Issue, _positions
from core.column_rules import _recompute

SEVERITY = {"blocking": BLOCKING, "warning": WARNING, "note": INFO, "info": INFO}
APP_DIR = Path(__file__).resolve().parent.parent


def checks_dir() -> Path:
    custom = os.environ.get("DATASCOPE_CHECKS_DIR")
    return Path(custom) if custom else APP_DIR / "custom_checks"


def finding(title: str, rows=None, severity: str = "warning", why: str = "", fix: str = "",
            columns: Sequence[str] = (), count: Optional[int] = None) -> Issue:
    """Build a finding. `rows`: a boolean mask over df, or a list of row positions."""
    if severity not in SEVERITY:
        raise ValueError("severity must be 'blocking', 'warning' or 'note'")
    positions: List[int] = []
    n = count or 0
    if rows is not None:
        if isinstance(rows, pd.Series) and rows.dtype == bool:
            mask = rows.fillna(False).astype(bool)
            positions, n = _positions(mask), int(mask.sum()) if count is None else count
        else:
            positions = [int(r) for r in rows]
            n = len(positions) if count is None else count
            positions = positions[:200]
    return Issue("custom_check", SEVERITY[severity], title, why or "Defined by a custom check.",
                 fix or "See the custom check for what to do.", columns=[str(c) for c in columns],
                 count=n, rows=positions)


@dataclass
class LoadedCheck:
    name: str          # file name
    title: str
    func: object = None
    error: str = ""


def fingerprint(directory: Optional[Path] = None) -> str:
    """Changes whenever a check file is added, removed or edited (used as a cache key)."""
    d = directory or checks_dir()
    if not d.is_dir():
        return ""
    h = hashlib.sha256()
    for p in sorted(d.glob("*.py")):
        if not p.name.startswith("_"):
            h.update(p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def load_checks(directory: Optional[Path] = None) -> List[LoadedCheck]:
    d = directory or checks_dir()
    if not d.is_dir():
        return []
    loaded = []
    for p in sorted(d.glob("*.py")):
        if p.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"datascope_custom_{p.stem}", p)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            func = getattr(module, "check", None)
            if not callable(func):
                loaded.append(LoadedCheck(p.name, p.stem, error="it has no check(df, roles) function"))
                continue
            loaded.append(LoadedCheck(p.name, str(getattr(module, "TITLE", p.stem)), func))
        except Exception as exc:  # a broken file must not stop the app
            loaded.append(LoadedCheck(p.name, p.stem, error=f"{type(exc).__name__}: {exc}"))
    return loaded


def run_custom_checks(df: pd.DataFrame, roles: Dict[str, Optional[str]],
                      directory: Optional[Path] = None) -> Tuple[List[Issue], List[str], List[str]]:
    """(findings, passed lines, names of checks that ran)."""
    issues: List[Issue] = []
    passed: List[str] = []
    names: List[str] = []
    for c in load_checks(directory):
        names.append(c.name)
        if c.error:
            issues.append(Issue("custom_check_error", WARNING, f"Custom check {c.name} could not run",
                                f"The check was skipped: {c.error}.", f"Fix {c.name} in {checks_dir()}."))
            continue
        view = df.copy()     # a check must not change the data the other checks see
        try:
            out = c.func(view, dict(roles)) or []
            out = list(out)
            bad = [o for o in out if not isinstance(o, Issue)]
            if bad:
                raise TypeError("check() must return a list of finding(...) results")
        except Exception as exc:
            last = traceback.extract_tb(exc.__traceback__)[-1]
            issues.append(Issue("custom_check_error", WARNING, f"Custom check {c.name} failed",
                                f"{type(exc).__name__}: {exc} (line {last.lineno}). The check was skipped.",
                                f"Fix {c.name} in {checks_dir()}."))
            continue
        for o in out:
            o.source = o.source or c.name
        issues += out
        if not out:
            passed.append(f"Custom check: {c.title}")
    return issues, passed, names


def apply_custom_checks(result: CheckResult, df: pd.DataFrame, directory: Optional[Path] = None) -> CheckResult:
    issues, ok, names = run_custom_checks(df, result.roles, directory)
    if not names:
        return result
    return _recompute(result, issues, ok)
