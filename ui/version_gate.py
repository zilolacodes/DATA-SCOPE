"""
Readiness verdict for the Compare page.

Answers one question about the second file: is it safe to train or evaluate on,
given the first? Two situations are supported, chosen by the user:
  * a new version of the same data (release check)
  * a training set and a test set (split check: overlap, unseen classes, time order)
"""

from typing import Optional

import pandas as pd
import streamlit as st

from core.readiness_report import build_pair_record, to_html, to_json
from core.version_checks import SPLIT, THRESHOLDS, VERSION
from core.parsing import SUPPORTED_EXTENSIONS
from ui.cache import cached_infer_roles, cached_run_version_checks, load_csv
from ui.readiness import NONE, render_result
from ui.settings_panel import render_settings_panel
from ui.state import KEY_COMPARE_GATE_MODE

MODE_LABELS = {VERSION: "New version of the same data", SPLIT: "Training set and test set"}

ADVICE = {
    VERSION: {
        "ready": "Nothing changed that would break a pipeline or shift a model.",
        "warn": "Safe to load, but some changes may shift model behaviour. Review before retraining.",
        "block": "Something changed that will break code or invalidate a model. Resolve it before using this version.",
    },
    SPLIT: {
        "ready": "The test set (and validation set, if added) is independent of the training set and covers the same classes.",
        "warn": "The split is usable, but the test score may not reflect real performance. Review the warnings.",
        "block": "The test score would be misleading. Fix the split before evaluating.",
    },
}


def _stem(name: str) -> str:
    return name.rsplit(".", 1)[0]


def _pick(label: str, help_text: str, columns, guess: Optional[str], key: str) -> Optional[str]:
    options = [NONE] + [str(c) for c in columns]
    if st.session_state.get(key) in options:
        choice = st.selectbox(label, options, key=key, help=help_text)
    else:
        st.session_state.pop(key, None)
        index = options.index(str(guess)) if guess is not None and str(guess) in options else 0
        choice = st.selectbox(label, options, index=index, key=key, help=help_text)
    return None if choice == NONE else choice


def render_version_gate(b_df: pd.DataFrame, a_df: pd.DataFrame, b_bytes: bytes, a_bytes: bytes,
                        b_name: str, a_name: str, delimiter: str,
                        b_enc: Optional[str], a_enc: Optional[str], token: str) -> Optional[str]:
    """Render the verdict section. Returns the chosen ID column (or None) for record matching."""
    with st.container(key="gate_card"):
        st.markdown("""
        <div class="datascope-card-header">
            <div class="datascope-card-badge">Readiness</div>
            <div class="datascope-card-title">Can you use the second file?</div>
            <div class="datascope-card-subtitle">Checks the second file against the first for changes that break pipelines, shift models or inflate test scores.</div>
        </div>
        """, unsafe_allow_html=True)
        mode = st.segmented_control(
            "These files are",
            options=[VERSION, SPLIT],
            format_func=MODE_LABELS.get,
            default=VERSION,
            key=KEY_COMPARE_GATE_MODE,
            help="A new version is checked for changes. A train/test pair is also checked for shared rows, unseen classes and time order.",
        ) or VERSION

        val = None   # (df, bytes, name, encoding) of an optional validation set
        if mode == SPLIT:
            val_file = st.file_uploader(
                "Validation set (optional): CSV, Parquet or Excel", type=SUPPORTED_EXTENSIONS,
                key=f"gate_val_{token}",
                help="Add it to check train/validation and validation/test for shared rows as well.",
            )
            if val_file is not None:
                v_bytes = val_file.getvalue()
                v_res = load_csv(v_bytes, delimiter=delimiter, name=val_file.name)
                if v_res.error or v_res.df is None:
                    st.error(f"The validation set could not be read. {v_res.error or ''}")
                else:
                    val = (v_res.df, v_bytes, val_file.name, v_res.encoding)

        shared = [c for c in b_df.columns if c in a_df.columns]
        guess = cached_infer_roles(a_bytes, delimiter=delimiter, name=a_name)
        c1, c2, c3 = st.columns(3)
        with c1:
            target = _pick("Target (what the model predicts)", "Enables class checks.", shared,
                           guess["target"], f"gate_target_{token}")
        with c2:
            id_col = _pick("ID column", "Used to match rows. In a split, any ID in both files is a leak.",
                           shared, guess["id"], f"gate_id_{token}")
        with c3:
            time_col = _pick("Time column", "In a split, checks that test rows come after training rows.",
                             shared, guess["time"], f"gate_time_{token}")
        group_col = None
        role_keys = {"target": f"gate_target_{token}", "id": f"gate_id_{token}", "time": f"gate_time_{token}"}
        if mode == SPLIT:
            g1, _ = st.columns([1, 2])
            with g1:
                group_col = _pick("Group column (optional)",
                                  "Rows that belong together: a customer, patient or device. "
                                  "Any group on both sides of the split is a leak.",
                                  shared, None, f"gate_group_{token}")
            role_keys["group"] = f"gate_group_{token}"
        ignore, thresholds, _ = render_settings_panel(
            shared, "compare", token, role_keys,
            {"target": target, "id": id_col, "time": time_col, "group": group_col}, with_thresholds=True,
        )

    result = cached_run_version_checks(b_bytes, a_bytes, delimiter, b_name, a_name,
                                       mode, target, id_col, time_col, ignore, tuple(sorted(thresholds.items())),
                                       val[1] if val else None, val[2] if val else None, group_col)
    second = "test set" if mode == SPLIT else "new version"
    frames = {_stem(b_name): b_df, _stem(a_name): a_df}
    if val:
        frames[_stem(val[2])] = val[0]
    render_result(result, a_df, advice=ADVICE[mode], rows_caption=f"Example rows from the {second}", frames=frames)

    validation = ({"name": val[2], "raw": val[1], "rows": len(val[0]), "columns": len(val[0].columns),
                   "encoding": val[3]} if val else None)
    record = build_pair_record(result, mode, b_name, b_bytes, a_name, a_bytes, len(b_df), len(b_df.columns),
                               delimiter, (b_enc, a_enc), ".", thresholds={**THRESHOLDS, **thresholds},
                               ignored=list(ignore), validation=validation)
    stem = f"{_stem(b_name)}_vs_{_stem(a_name)}" + (f"_vs_{_stem(val[2])}" if val else "")
    d1, d2, _ = st.columns([1.3, 1.3, 3])
    with d1:
        st.download_button("Download report (HTML)", to_html(record), file_name=f"{stem}_readiness.html",
                           mime="text/html", icon=":material/description:", width="stretch",
                           key=f"gate_html_{token}",
                           help="Verdict, every finding, both files' SHA-256 and the thresholds used.")
    with d2:
        st.download_button("Download results (JSON)", to_json(record), file_name=f"{stem}_readiness.json",
                           mime="application/json", icon=":material/data_object:", width="stretch",
                           key=f"gate_json_{token}", help="The same results in machine-readable form.")
    return id_col
