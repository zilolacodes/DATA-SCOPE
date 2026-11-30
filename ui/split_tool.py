"""
"Make a train/test split" tool on the Check page.

Builds the split in memory, runs DATA-SCOPE's own split checks on the result, and
offers the parts as a zip. The uploaded file is never changed.
"""

from typing import Optional

import pandas as pd
import streamlit as st

from core.splitter import SplitError, export_zip, make_split
from core.version_checks import run_split_checks

METHOD_LABELS = {
    "random": "Random (stratified by target)",
    "group": "By group (customer, patient…)",
    "time": "By time (past → future)",
}
METHOD_HELP = {
    "random": "Rows are shuffled with a fixed seed. Each target class keeps the same share in every part. "
              "Duplicate rows and rows sharing an ID stay together.",
    "group": "Every row of a group goes to the same part, so a customer or patient is never on both sides.",
    "time": "The latest rows become the test set. Use this when the model will predict the future.",
}
NONE = "(none)"


@st.cache_data(show_spinner="Making the split…", max_entries=8)
def _cached_split(raw: bytes, name: str, delimiter: str, method: str, test_pct: int, val_pct: int, seed: int,
                  target: Optional[str], id_col: Optional[str], time_col: Optional[str], group: Optional[str],
                  sha256: str, fmt: str):
    from ui.cache import load_csv
    df = load_csv(raw, delimiter=delimiter, name=name).df
    res = make_split(df, method, test_pct / 100, val_pct / 100, target=target, group=group, time=time_col,
                     seed=seed, id_col=id_col)
    p = res.parts
    check = run_split_checks(p["train"], p["test"], p.get("validation"),
                             {"target": target, "id": id_col, "time": time_col, "group": group},
                             names=("train", "test", "validation"))
    return res.summary(), check, export_zip(res, name, sha256, check, fmt)


def render_split_tool(df: pd.DataFrame, raw: bytes, name: str, delimiter: str, encoding: Optional[str],
                      sha256: str, roles: dict, token: str) -> None:
    with st.expander("Make a train/test split", icon=":material/call_split:"):
        st.caption("Makes the split as new files, then runs the leak checks on it. Your file is not changed.")
        c1, c2, c3, c4 = st.columns([2.2, 1, 1, 1])
        with c1:
            method = st.selectbox("Method", list(METHOD_LABELS), format_func=METHOD_LABELS.get,
                                  key=f"split_method_{token}", help=" ".join(METHOD_HELP.values()))
        with c2:
            test_pct = st.number_input("Test %", 5, 50, 20, 5, key=f"split_test_{token}")
        with c3:
            val_pct = st.number_input("Validation %", 0, 40, 0, 5, key=f"split_val_{token}",
                                      help="0 for no validation set.")
        with c4:
            seed = st.number_input("Seed", 0, 2**31 - 1, 42, 1, key=f"split_seed_{token}",
                                   help="The same seed always gives the same split.")
        group = None
        if method == "group":
            options = [NONE] + [str(c) for c in df.columns]
            g = st.selectbox("Group column", options, key=f"split_group_{token}",
                             help="Rows that belong together: a customer, household, patient or device.")
            group = None if g == NONE else g
        st.caption(METHOD_HELP[method]
                   + (f" Time column: **{roles.get('time')}**." if method == "time" and roles.get("time") else "")
                   + (" Set a time column in Column roles first." if method == "time" and not roles.get("time") else ""))

        fmt = "parquet" if encoding == "parquet" else "csv"
        params = (method, int(test_pct), int(val_pct), int(seed), roles.get("target"), roles.get("id"),
                  roles.get("time"), group)
        done_key = f"split_done_{token}"
        if st.button("Make split", icon=":material/call_split:", key=f"split_go_{token}"):
            st.session_state[done_key] = params
        if st.session_state.get(done_key) != params:     # not made yet, or settings changed since
            return
        try:
            summary, check, zipped = _cached_split(raw, name, delimiter, method, int(test_pct), int(val_pct),
                                                   int(seed), roles.get("target"), roles.get("id"),
                                                   roles.get("time"), group, sha256, fmt)
        except SplitError as exc:
            st.error(str(exc))
            return

        sizes = summary["rows"]
        total = sum(sizes.values())
        st.dataframe(pd.DataFrame([{"Part": k, "Rows": v, "Share": f"{v / total:.0%}"} for k, v in sizes.items()]),
                     hide_index=True, width="content")
        for note in summary["notes"]:
            st.caption(note)
        leaks = [i for i in check.issues if i.check in ("split_overlap", "split_near_duplicates",
                                                        "split_group_overlap", "target_unseen_classes")]
        if leaks:
            st.error("The split checks found a leak: " + "; ".join(i.title for i in leaks))
        else:
            st.success("Checked: no shared rows, no near-duplicates, no group on both sides, "
                       "no class only in the test set.")
            if any(i.check == "split_time_overlap" for i in check.issues) and method != "time":
                st.caption("The parts are not in time order. That is fine for most models; if the model will "
                           "predict the future, choose **By time** instead.")
            other = [i for i in check.issues if i.severity == "warning" and i.check != "split_time_overlap"]
            if other:
                st.caption("Also noted: " + "; ".join(i.title for i in other[:3]))
        stem = name.rsplit(".", 1)[0]
        st.download_button(f"Download split ({fmt.upper()} files + report, .zip)", zipped,
                           file_name=f"{stem}_split_{method}_seed{int(seed)}.zip", mime="application/zip",
                           icon=":material/download:", key=f"split_dl_{token}", on_click="ignore")
