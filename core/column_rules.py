"""
Column rules: checks a team defines for its own data, without writing code.

Each rule names a column, a kind, a value and a severity:

    {"column": "age",      "rule": "range",     "value": "0..120",          "severity": "blocking"}
    {"column": "country",  "rule": "allowed",   "value": "UZ, KZ, KG",      "severity": "warning"}
    {"column": "email",    "rule": "pattern",   "value": "[^@\\s]+@[^@\\s]+", "severity": "warning"}
    {"column": "order_id", "rule": "not_empty", "value": "",                "severity": "blocking"}
    {"column": "order_id", "rule": "unique",    "value": "",                "severity": "blocking"}

Empty cells are only judged by "not_empty"; the other rules check filled cells, so
one missing value is not reported twice. Values are compared as written in the file
(after trimming spaces for range, allowed and pattern). The DataFrame is not modified.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

import pandas as pd

from core.checks import (BLOCKING, NOT_READY, READY, READY_WITH_WARNINGS, SEVERITY_ORDER, WARNING, CheckResult,
                         Issue, _missing_mask, _numeric, _positions)

RULE_KINDS = {
    "range": "Numbers between min and max, written as 0..120 (either side may be empty: ..120, 0..)",
    "allowed": "Only these values, separated by commas",
    "pattern": "Every value matches this regular expression (the whole value)",
    "not_empty": "No empty or space-only cells",
    "unique": "No value appears twice",
}
SEVERITIES = {"blocking": BLOCKING, "warning": WARNING}


class RuleError(ValueError):
    pass


def parse_range(value: str) -> Tuple[float, float]:
    text = str(value).replace(" ", "")
    if ".." not in text:
        raise RuleError(f"Range {value!r} must be written as min..max, e.g. 0..120")
    lo, hi = text.split("..", 1)
    try:
        lo_v = float(lo.replace(",", ".")) if lo else float("-inf")
        hi_v = float(hi.replace(",", ".")) if hi else float("inf")
    except ValueError:
        raise RuleError(f"Range {value!r}: min and max must be numbers") from None
    if lo_v > hi_v:
        raise RuleError(f"Range {value!r}: min is larger than max")
    return lo_v, hi_v


def validate(rules: List[Dict]) -> List[Dict]:
    """Normalise and check rules; raises RuleError with a plain message."""
    out = []
    for n, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            raise RuleError(f"Rule {n} must be an object with column, rule, value and severity")
        unknown = set(r) - {"column", "rule", "value", "severity"}
        if unknown:
            raise RuleError(f"Rule {n}: unknown field(s) {', '.join(sorted(unknown))}")
        col = str(r.get("column") or "").strip()
        kind = str(r.get("rule") or "").strip()
        value = "" if r.get("value") is None else str(r.get("value"))
        sev = str(r.get("severity") or "warning").strip().lower()
        if not col:
            raise RuleError(f"Rule {n}: column is missing")
        if kind not in RULE_KINDS:
            raise RuleError(f"Rule {n}: rule must be one of {', '.join(RULE_KINDS)}")
        if sev not in SEVERITIES:
            raise RuleError(f"Rule {n}: severity must be blocking or warning")
        if kind == "range":
            parse_range(value)
        elif kind == "allowed" and not [v for v in value.split(",") if v.strip()]:
            raise RuleError(f"Rule {n}: list the allowed values, separated by commas")
        elif kind == "pattern":
            if not value:
                raise RuleError(f"Rule {n}: the pattern is empty")
            try:
                re.compile(value)
            except re.error as exc:
                raise RuleError(f"Rule {n}: the pattern is not a valid regular expression ({exc})") from None
        out.append({"column": col, "rule": kind, "value": value, "severity": sev})
    return out


def _describe(rule: Dict) -> str:
    kind, v = rule["rule"], rule["value"]
    if kind == "range":
        lo, hi = (part.strip() for part in v.replace(" ", "").split("..", 1))
        if lo and hi:
            return f"be between {lo} and {hi}"
        return f"be at least {lo}" if lo else f"be at most {hi}"
    if kind == "allowed":
        return "be one of: " + ", ".join(x.strip() for x in v.split(",") if x.strip())
    if kind == "pattern":
        return f"match {v}"
    return {"not_empty": "be filled in", "unique": "be unique"}[kind]


def run_column_rules(df: pd.DataFrame, rules: List[Dict], decimal_separator: str = ".") -> Tuple[List[Issue], List[str]]:
    """Issues and passed-check lines for the given rules."""
    issues: List[Issue] = []
    passed: List[str] = []
    for rule in validate(rules):
        col, kind, sev = rule["column"], rule["rule"], SEVERITIES[rule["severity"]]
        label = f"\"{col}\" must {_describe(rule)}"
        if col not in df.columns:
            issues.append(Issue("rule_missing_column", WARNING, f"Rule column \"{col}\" is not in this file",
                                f"The rule ({label}) could not run.", "Fix the column name in the rule, or remove it.",
                                columns=[col], count=0))
            continue
        s = df[col]
        empty = _missing_mask(s)
        text = s.astype("string").fillna("").str.strip()
        if kind == "not_empty":
            bad = empty
        elif kind == "unique":
            bad = ~empty & text.duplicated(keep=False)
        elif kind == "allowed":
            allowed = {v.strip() for v in rule["value"].split(",") if v.strip()}
            bad = ~empty & ~text.isin(allowed)
        elif kind == "pattern":
            bad = ~empty & ~text.str.fullmatch(rule["value"]).fillna(False).astype(bool)
        else:  # range
            lo, hi = parse_range(rule["value"])
            num = _numeric(s, decimal_separator)
            bad = ~empty & (num.isna() | (num < lo) | (num > hi))
        bad = bad.fillna(False).astype(bool)
        n = int(bad.sum())
        if not n:
            passed.append(f"Rule: {label}")
            continue
        examples = text[bad].value_counts().head(5)
        details = [{"value": "(empty)" if v == "" else v, "rows": int(c)} for v, c in examples.items()]
        issues.append(Issue(
            "column_rule", sev,
            f"{n:,} {'row breaks' if n == 1 else 'rows break'} the rule: {label}",
            "Your team defined this rule for the data; rows that break it are outside what the model was meant to see.",
            "Correct these values at the source, or update the rule if it no longer applies.",
            columns=[col], count=n, rows=_positions(bad), details=details,
        ))
    return issues, passed


def apply_rules(result: CheckResult, df: pd.DataFrame, rules: List[Dict], decimal_separator: str = ".") -> CheckResult:
    """A copy of `result` with the column-rule findings added and the verdict recomputed."""
    if not rules:
        return result
    extra, ok = run_column_rules(df, rules, decimal_separator)
    return _recompute(result, extra, ok)


def _recompute(result: CheckResult, extra: List[Issue], ok: List[str]) -> CheckResult:
    """A copy of `result` with extra findings and passed lines, and the verdict worked out again."""
    issues = sorted(list(result.issues) + extra, key=lambda i: (SEVERITY_ORDER[i.severity], -i.count))
    if any(i.severity == BLOCKING for i in issues):
        verdict = NOT_READY
    elif any(i.severity == WARNING for i in issues):
        verdict = READY_WITH_WARNINGS
    else:
        verdict = READY
    return CheckResult(verdict, issues, list(result.passed) + ok, result.roles, result.n_rows, result.n_cols)
