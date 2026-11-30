"""
Settings panel: ignore columns, adjust two-file thresholds, and save or load
the whole set (with the column roles) as datascope_settings.json.

Loading happens in the uploader's on_change callback, which runs before the
page is drawn, so the role pickers and inputs show the loaded values at once.
"""

from typing import Dict, List, Optional, Tuple

import streamlit as st

import pandas as pd

from core.column_rules import RULE_KINDS, RuleError, validate as validate_rules
from core.settings import ROLE_KEYS, THRESHOLD_HELP, Settings, SettingsError
from core.version_checks import THRESHOLDS

NONE = "(none)"
THRESHOLD_LABELS = {
    "missing_shift_warn_pp": "Empty cells: warn at + points",
    "missing_shift_block_pp": "Empty cells: block at + points",
    "row_drop_warn": "Row drop: warn at share",
    "mean_shift_warn_sd": "Mean shift: warn at std devs",
    "category_share_warn_pp": "Category share: warn at points",
    "min_z": "Noise filter: min. standard errors",
}
STEP = {"row_drop_warn": 0.05, "mean_shift_warn_sd": 0.05, "min_z": 0.5}


def _keys(scope: str, token: str) -> Dict[str, str]:
    return {
        "upload": f"settings_upload_{scope}_{token}",
        "ignore": f"settings_ignore_{scope}_{token}",
        "msg": f"settings_msg_{scope}_{token}",
        "rules": f"settings_rules_{scope}_{token}",
        "rules_ver": f"settings_rules_ver_{scope}_{token}",
        **{f"th_{k}": f"settings_th_{k}_{scope}_{token}" for k in THRESHOLDS},
    }


def _on_upload(scope: str, token: str, columns: List[str], role_keys: Dict[str, str], with_thresholds: bool):
    k = _keys(scope, token)
    up = st.session_state.get(k["upload"])
    if up is None:
        return
    try:
        s = Settings.from_json(up.getvalue())
    except SettingsError as exc:
        st.session_state[k["msg"]] = ("error", str(exc))
        return
    roles, ignore, notes = s.apply(columns)
    for role in ROLE_KEYS:
        if role in role_keys:   # pages without a picker for this role keep it only in the file
            st.session_state[role_keys[role]] = roles[role] if roles[role] is not None else NONE
    st.session_state[k["ignore"]] = list(ignore)
    st.session_state[k["rules"]] = list(s.column_rules)
    st.session_state[k["rules_ver"]] = st.session_state.get(k["rules_ver"], 0) + 1   # redraw the table
    if with_thresholds:
        for name, value in s.effective_thresholds().items():
            if name in THRESHOLD_LABELS:
                st.session_state[k[f"th_{name}"]] = float(value)
    text = f"Loaded {up.name}."
    if notes:
        text += " " + "; ".join(notes) + "."
    st.session_state[k["msg"]] = ("success", text)


def _rules_editor(cols: List[str], k: Dict[str, str]) -> List[Dict]:
    """Editable table of column rules; returns the valid rules (errors shown inline)."""
    st.caption("Column rules: your own checks, no code needed. Each broken rule becomes a finding.")
    saved = st.session_state.get(k["rules"], [])
    table = pd.DataFrame(saved, columns=["column", "rule", "value", "severity"]) if saved else \
        pd.DataFrame({"column": pd.Series(dtype="object"), "rule": pd.Series(dtype="object"),
                      "value": pd.Series(dtype="object"), "severity": pd.Series(dtype="object")})
    edited = st.data_editor(
        table, num_rows="dynamic", hide_index=True, width="stretch",
        key=f"settings_rules_editor_{k['rules']}_{st.session_state.get(k['rules_ver'], 0)}",
        column_config={
            "column": st.column_config.SelectboxColumn("Column", options=cols, required=True),
            "rule": st.column_config.SelectboxColumn("Rule", options=list(RULE_KINDS), required=True,
                                                     help="; ".join(f"{n}: {d}" for n, d in RULE_KINDS.items())),
            "value": st.column_config.TextColumn("Value", help="range: 0..120 · allowed: a, b, c · pattern: a regular "
                                                               "expression · not_empty / unique: leave blank"),
            "severity": st.column_config.SelectboxColumn("Severity", options=["blocking", "warning"],
                                                         default="warning", required=True),
        },
    )
    rows = [r for r in edited.to_dict("records") if any(str(v or "").strip() for v in r.values())]
    complete = [r for r in rows if r.get("column") and r.get("rule")]
    try:
        rules = validate_rules([{**r, "severity": r.get("severity") or "warning",
                                 "value": "" if r.get("value") is None else r["value"]} for r in complete])
    except RuleError as exc:
        st.error(f"Rules not applied: {exc}")
        return []
    if len(complete) < len(rows):
        st.caption("Rows without a column and a rule are not used yet.")
    return rules


def render_settings_panel(columns, scope: str, token: str, role_keys: Dict[str, str],
                          roles: Dict[str, Optional[str]], with_thresholds: bool = False,
                          with_rules: bool = False,
                          ) -> Tuple[Tuple[str, ...], Dict[str, float], List[Dict]]:
    """
    Draw the panel; return (ignored columns, threshold overrides, column rules).
    `role_keys` are the session-state keys of the page's role pickers;
    `roles` their current values (saved into the settings file).
    """
    cols = [str(c) for c in columns]
    k = _keys(scope, token)
    ignored = st.session_state.get(k["ignore"], [])
    n_rules = len(st.session_state.get(k["rules"], []))
    label = "Settings" + (f" · {len(ignored)} column{'s' if len(ignored) != 1 else ''} ignored" if ignored else "")
    if with_rules and n_rules:
        label += f" · {n_rules} rule{'s' if n_rules != 1 else ''}"

    overrides: Dict[str, float] = {}
    with st.expander(label, icon=":material/tune:"):
        msg = st.session_state.pop(k["msg"], None)
        if msg:
            (st.error if msg[0] == "error" else st.success)(msg[1])

        ignore = st.multiselect(
            "Ignore these columns", cols, key=k["ignore"],
            help="Left out of every check, e.g. free-text notes or columns you will drop anyway. The file is not changed.",
        )

        if with_thresholds:
            st.caption("Thresholds for the two-file checks")
            names = list(THRESHOLD_LABELS)
            for row in (names[:3], names[3:]):
                for col, name in zip(st.columns(3), row):
                    with col:
                        default = float(THRESHOLDS[name])
                        kwargs = {} if k[f"th_{name}"] in st.session_state else {"value": default}
                        value = st.number_input(
                            THRESHOLD_LABELS[name], min_value=0.0, step=STEP.get(name, 1.0),
                            key=k[f"th_{name}"], help=THRESHOLD_HELP[name], **kwargs,
                        )
                        if value != default:
                            overrides[name] = float(value)
            if overrides.get("missing_shift_block_pp", THRESHOLDS["missing_shift_block_pp"]) < \
                    overrides.get("missing_shift_warn_pp", THRESHOLDS["missing_shift_warn_pp"]):
                st.warning("The block level for empty cells is below the warn level; using the warn level for both.")
                overrides["missing_shift_block_pp"] = overrides.get("missing_shift_warn_pp",
                                                                    THRESHOLDS["missing_shift_warn_pp"])

        rules: List[Dict] = []
        if with_rules:
            rules = _rules_editor(cols, k)
        current = Settings(dict(roles), list(ignore), overrides, rules)
        c1, c2 = st.columns(2)
        with c1:
            st.file_uploader(
                "Load settings (.json)", type=["json"], key=k["upload"],
                on_change=_on_upload, args=(scope, token, cols, role_keys, with_thresholds),
                help="A settings file saved from DATA-SCOPE. Also accepted by the command line (--settings).",
            )
        with c2:
            st.download_button(
                "Save settings (.json)", current.to_json(), file_name="datascope_settings.json",
                mime="application/json", icon=":material/save:", width="stretch", key=f"settings_save_{scope}_{token}",
                help="Column roles, ignored columns, thresholds and column rules, to reuse on the next file or in CI.",
            )
    return tuple(ignore), overrides, rules
