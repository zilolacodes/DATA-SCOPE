"""
Saved check settings: one small JSON file that makes runs repeatable.

    {
      "datascope_settings": 1,
      "roles": {"target": "churned", "id": "customer_id", "time": "signup_date", "group": "household"},
      "ignore_columns": ["notes"],
      "thresholds": {"missing_shift_warn_pp": 5.0, "mean_shift_warn_sd": 0.5},
      "column_rules": [{"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"}]
    }

The app can load and save it; the command line reads it with --settings.
Roles that are not columns of the file are ignored with a note, so one settings
file can serve several related files. Thresholds apply to two-file checks.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.column_rules import RuleError, validate as validate_rules
from core.version_checks import THRESHOLDS

FORMAT_VERSION = 1
ROLE_KEYS = ("target", "id", "time", "group")
THRESHOLD_HELP = {
    "missing_shift_warn_pp": "Warn when a column's empty cells rise by this many percentage points",
    "missing_shift_block_pp": "Block when a column's empty cells rise by this many percentage points",
    "row_drop_warn": "Warn when the new version loses this share of rows (0.2 = 20%)",
    "mean_shift_warn_sd": "Warn when a numeric mean moves by this many standard deviations",
    "category_share_warn_pp": "Warn when a category's share moves by this many percentage points",
    "max_categories": "Text columns with more distinct values are not treated as categories",
    "min_z": "A shift must also be this many standard errors from zero (filters out sampling noise)",
}


class SettingsError(ValueError):
    pass


@dataclass
class Settings:
    roles: Dict[str, Optional[str]] = field(default_factory=lambda: {k: None for k in ROLE_KEYS})
    ignore_columns: List[str] = field(default_factory=list)
    thresholds: Dict[str, float] = field(default_factory=dict)   # only values that differ from the defaults
    column_rules: List[Dict] = field(default_factory=list)       # see core.column_rules

    def __post_init__(self):
        # Always hold every role, so files written before a role existed load and compare equal.
        self.roles = {k: self.roles.get(k) for k in ROLE_KEYS}

    # -- serialisation ---------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "datascope_settings": FORMAT_VERSION,
            "roles": {k: self.roles.get(k) for k in ROLE_KEYS},
            "ignore_columns": list(self.ignore_columns),
            "thresholds": {k: self.thresholds[k] for k in THRESHOLDS if k in self.thresholds},
            "column_rules": list(self.column_rules),
        }

    def to_json(self) -> bytes:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False).encode("utf-8")

    @classmethod
    def from_dict(cls, data: dict) -> "Settings":
        if not isinstance(data, dict) or "datascope_settings" not in data:
            raise SettingsError("This is not a DATA-SCOPE settings file (the \"datascope_settings\" key is missing).")
        if data["datascope_settings"] != FORMAT_VERSION:
            raise SettingsError(f"Settings format {data['datascope_settings']!r} is not supported (expected {FORMAT_VERSION}).")
        unknown = set(data) - {"datascope_settings", "roles", "ignore_columns", "thresholds", "column_rules"}
        if unknown:
            raise SettingsError(f"Unknown setting(s): {', '.join(sorted(unknown))}.")

        roles_in = data.get("roles") or {}
        bad_roles = set(roles_in) - set(ROLE_KEYS)
        if bad_roles:
            raise SettingsError(f"Unknown role(s): {', '.join(sorted(bad_roles))}. Use target, id, time and group.")
        roles = {k: (str(roles_in[k]) if roles_in.get(k) not in (None, "") else None) for k in ROLE_KEYS}

        ignore = data.get("ignore_columns") or []
        if not isinstance(ignore, list):
            raise SettingsError("\"ignore_columns\" must be a list of column names.")

        th_in = data.get("thresholds") or {}
        bad_th = set(th_in) - set(THRESHOLDS)
        if bad_th:
            raise SettingsError(f"Unknown threshold(s): {', '.join(sorted(bad_th))}.")
        thresholds = {}
        for k, v in th_in.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                raise SettingsError(f"Threshold \"{k}\" must be a number of 0 or more.")
            thresholds[k] = float(v)
        if thresholds.get("missing_shift_block_pp", THRESHOLDS["missing_shift_block_pp"]) < \
                thresholds.get("missing_shift_warn_pp", THRESHOLDS["missing_shift_warn_pp"]):
            raise SettingsError("missing_shift_block_pp must be at least missing_shift_warn_pp.")
        rules_in = data.get("column_rules") or []
        if not isinstance(rules_in, list):
            raise SettingsError("\"column_rules\" must be a list of rules.")
        try:
            rules = validate_rules(rules_in)
        except RuleError as exc:
            raise SettingsError(str(exc)) from exc
        return cls(roles, [str(c) for c in ignore], thresholds, rules)

    @classmethod
    def from_json(cls, raw: bytes) -> "Settings":
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SettingsError(f"The settings file is not valid JSON: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def load(cls, path: str) -> "Settings":
        with open(path, "rb") as fh:
            return cls.from_json(fh.read())

    # -- applying to a file ------------------------------------------------------
    def effective_thresholds(self) -> Dict[str, float]:
        return {**THRESHOLDS, **self.thresholds}

    def apply(self, columns) -> Tuple[Dict[str, Optional[str]], Tuple[str, ...], List[str]]:
        """
        Roles and ignored columns that exist in `columns`, plus notes about the rest.
        A role pointing at an ignored column is dropped (an ignored column has no role).
        """
        cols = [str(c) for c in columns]
        notes = []
        ignore = tuple(c for c in self.ignore_columns if c in cols)
        missing_ignore = [c for c in self.ignore_columns if c not in cols]
        if missing_ignore:
            notes.append("Not in this file, so not ignored: " + ", ".join(missing_ignore))
        roles = {}
        for k in ROLE_KEYS:
            v = self.roles.get(k)
            if v is None:
                roles[k] = None
            elif v not in cols:
                roles[k] = None
                notes.append(f"Saved {k} column \"{v}\" is not in this file")
            elif v in ignore:
                roles[k] = None
                notes.append(f"Saved {k} column \"{v}\" is also in the ignore list; it was ignored")
            else:
                roles[k] = v
        return roles, ignore, notes
