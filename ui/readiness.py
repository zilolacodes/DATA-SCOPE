"""
Readiness section of "Check a dataset": column roles, the verdict, the ranked
list of issues (each with example rows and a fix), passed checks and the report.
"""

from typing import Optional

import pandas as pd
import streamlit as st

from core.checks import BLOCKING, WARNING, INFO, READY, READY_WITH_WARNINGS
from core import history
from core.dataset_card import build_dataset_card
from core.fix_script import build_fix_script, fix_count
from core.plugins import checks_dir, fingerprint as custom_fingerprint, load_checks
from core.readiness_report import APP_VERSION, build_record, to_html, to_json
from ui.cache import cached_column_quality_profile, cached_feature_signal, cached_infer_roles, cached_run_checks
from ui.settings_panel import render_settings_panel
from ui.split_tool import render_split_tool

NONE = "(none)"
SEVERITY_LABEL = {BLOCKING: ":red[**Blocking**]", WARNING: ":orange[**Warning**]", INFO: ":gray[**Note**]"}
SEVERITY_ICON = {BLOCKING: ":material/error:", WARNING: ":material/warning:", INFO: ":material/info:"}


def _role_picker(label: str, help_text: str, columns, guess: Optional[str], key: str) -> Optional[str]:
    options = [NONE] + [str(c) for c in columns]
    if st.session_state.get(key) in options:
        # Value already set (by the user, or by loading a settings file): no default, or Streamlit warns.
        choice = st.selectbox(label, options, key=key, help=help_text)
    else:
        st.session_state.pop(key, None)
        index = options.index(str(guess)) if guess is not None and str(guess) in options else 0
        choice = st.selectbox(label, options, index=index, key=key, help=help_text)
    return None if choice == NONE else choice


def render_readiness(df: pd.DataFrame, raw: bytes, delimiter: str, name: str,
                     encoding: str, decimal_sep: str, token: str) -> None:
    guess = cached_infer_roles(raw, delimiter=delimiter, name=name)

    with st.container(key="roles_card"):
        st.markdown("""
        <div class="datascope-card-header">
            <div class="datascope-card-badge">Column roles</div>
            <div class="datascope-card-title">What is each column for?</div>
            <div class="datascope-card-subtitle">Guessed from names and values. Training checks (labels, leakage, dates) use these, so correct them if a guess is wrong.</div>
        </div>
        """, unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            target = _role_picker("Target (what the model predicts)", "Enables label, imbalance and leakage checks.",
                                  df.columns, guess["target"], f"role_target_{token}")
        with c2:
            id_col = _role_picker("ID column", "One value per row. Checked for gaps and repeats; excluded from features.",
                                  df.columns, guess["id"], f"role_id_{token}")
        with c3:
            time_col = _role_picker("Time column", "Checked for unreadable and future dates.",
                                    df.columns, guess["time"], f"role_time_{token}")
        ignore, _, rules = render_settings_panel(
            df.columns, "check", token,
            {"target": f"role_target_{token}", "id": f"role_id_{token}", "time": f"role_time_{token}"},
            {"target": target, "id": id_col, "time": time_col}, with_rules=True,
        )

    rule_key = tuple(tuple(sorted(r.items())) for r in rules)
    result = cached_run_checks(raw, delimiter, name, decimal_sep, target, id_col, time_col, ignore, rule_key,
                               custom_fingerprint())
    custom = [c.name for c in load_checks()]
    if custom:
        st.caption(f"Custom checks from {checks_dir().name}/: " + ", ".join(custom))
    extra = "" if target else " Set a target column to run the label and leakage checks."
    render_result(result, df, extra_advice=extra)

    signal = cached_feature_signal(raw, delimiter, name, decimal_sep, target, id_col, time_col, ignore)
    if signal:
        render_feature_signal(signal, target)

    record = build_record(result, name, raw, delimiter, encoding or "unknown", decimal_sep, ignored=list(ignore),
                          signal=signal, rules=rules)
    stem = name.rsplit(".", 1)[0]
    d1, d2, d3, d4 = st.columns([1.3, 1.3, 1.5, 1.2])
    with d1:
        st.download_button("Download report (HTML)", to_html(record), file_name=f"{stem}_readiness.html",
                           mime="text/html", icon=":material/description:", width="stretch",
                           help="A self-contained page with the verdict, every finding, the file's SHA-256 and the settings used.")
    with d2:
        st.download_button("Download results (JSON)", to_json(record), file_name=f"{stem}_readiness.json",
                           mime="application/json", icon=":material/data_object:", width="stretch",
                           help="The same results in a machine-readable form, for notebooks or CI.")
    n_fix = fix_count(result)
    if n_fix or result.issues:
        script = build_fix_script(result, name, delimiter, encoding, record["file"]["sha256"], APP_VERSION,
                                  ignored=list(ignore))
        with d3:
            st.download_button(
                f"Download fix script ({n_fix} fix{'es' if n_fix != 1 else ''})", script.encode("utf-8"),
                file_name=f"{stem}_fix.py", mime="text/x-python", icon=":material/build:", width="stretch",
                help="A pandas script that applies the suggested fixes and writes a new file "
                     f"({stem}_fixed). Your original file is never changed. Fixes that need judgement "
                     "are included as comments.",
            )
    with d4:
        profile = cached_column_quality_profile(raw, delimiter=delimiter, decimal_separator=decimal_sep, name=name)
        read_as = record["settings"]["delimiter"]
        read_as = (f"{read_as.capitalize()} file" if read_as in ("parquet", "excel")
                   else f"{read_as}-separated, {record['settings']['encoding']}")
        card = build_dataset_card(result, df.drop(columns=[c for c in ignore if c in df.columns]),
                                  {"name": name, "sha256": record["file"]["sha256"], "bytes": record["file"]["bytes"],
                                   "read_as": read_as}, profile, signal, APP_VERSION, ignored=list(ignore), rules=rules)
        st.download_button(
            "Dataset card (.md)", card.encode("utf-8"), file_name=f"{stem}_dataset_card.md", mime="text/markdown",
            icon=":material/badge:", width="stretch",
            help="A datasheet for this file: shape, columns, target balance, findings and how to reproduce them, "
                 "with sections for you to fill in (source, purpose, licence). Contains no row-level data.",
        )

    render_history(result, name, record["file"]["sha256"], record["file"]["bytes"], token)
    render_split_tool(df, raw, name, delimiter, encoding, record["file"]["sha256"],
                      {"target": target, "id": id_col, "time": time_col}, token)


ADVICE = {
    "ready": "No problems found that would affect training.",
    "warn": "Usable, but review the warnings before training.",
    "block": "Fix the blocking issues before training: they will distort or invalidate results.",
}


def render_result(result, df: pd.DataFrame, extra_advice: str = "", advice: Optional[dict] = None,
                  rows_caption: str = "Example rows", frames: Optional[dict] = None) -> None:
    """Verdict banner, ranked issues (with example rows from `df`) and passed checks."""
    counts = result.counts
    verdict_class = {READY: "ready", READY_WITH_WARNINGS: "warn"}.get(result.verdict, "block")
    parts = []
    if counts[BLOCKING]:
        parts.append(f"{counts[BLOCKING]} blocking")
    if counts[WARNING]:
        parts.append(f"{counts[WARNING]} warning{'s' if counts[WARNING] != 1 else ''}")
    if counts[INFO]:
        parts.append(f"{counts[INFO]} note{'s' if counts[INFO] != 1 else ''}")
    parts.append(f"{len(result.passed)} checks passed")
    text = (advice or ADVICE)[verdict_class] + extra_advice
    st.markdown(f"""
    <div class="datascope-verdict datascope-verdict-{verdict_class}">
        <div class="datascope-verdict-label">{result.verdict}</div>
        <div class="datascope-verdict-counts">{" · ".join(parts)}</div>
        <div class="datascope-verdict-advice">{text}</div>
    </div>
    """, unsafe_allow_html=True)

    for n, issue in enumerate(result.issues):
        label = f"{SEVERITY_LABEL[issue.severity]}  {issue.title}"
        with st.expander(label, expanded=(issue.severity == BLOCKING and n < 3), icon=SEVERITY_ICON[issue.severity]):
            st.markdown(f"**Why it matters.** {issue.why}  \n**What to do.** {issue.fix}")
            if issue.details:
                table = pd.DataFrame(issue.details)
                table.columns = [str(c).replace("_", " ")[:1].upper() + str(c).replace("_", " ")[1:] for c in table.columns]
                st.dataframe(table, hide_index=True, width="stretch")
            src = (frames or {}).get(getattr(issue, "source", ""))
            frame = src if src is not None else df
            if issue.rows:
                shown = issue.rows[:200]
                cols = list(dict.fromkeys([c for c in issue.columns if c in frame.columns] +
                                          [c for c in frame.columns if c not in issue.columns]))
                caption = f"Example rows from \"{issue.source}\"" if src is not None else rows_caption
                st.caption(f"{caption} ({len(shown):,} of {issue.count if issue.count >= len(issue.rows) else len(issue.rows):,}; row numbers start at 0)")
                st.dataframe(frame.iloc[shown][cols], width="stretch", height=min(38 + 35 * len(shown), 320))
            if issue.code:
                st.code(issue.code, language="python")

    if result.passed:
        with st.expander(f"Passed checks ({len(result.passed)})", icon=":material/check_circle:"):
            st.markdown("\n".join(f"- {p}" for p in result.passed))


def render_feature_signal(signal, target: str) -> None:
    """Table of how much each feature tells about the target, strongest first."""
    near = [r["column"] for r in signal if r["score"] >= 0.9]
    weak = sum(1 for r in signal if r["score"] < 0.02)
    with st.expander(f"Feature signal toward \"{target}\" ({len(signal)} columns)", icon=":material/insights:",
                     expanded=bool(near)):
        st.caption(
            "Share of the target's uncertainty each column removes on its own (0 = nothing, 1 = decides it). "
            "Single columns only: a column can still help in combination with others."
        )
        if near:
            st.warning("Near-perfect: " + ", ".join(f"**{c}**" for c in near)
                       + ". A column that almost decides the target is usually recorded after the outcome. "
                         "Confirm it is known at prediction time.")
        table = pd.DataFrame(signal)[["column", "score", "signal", "kind", "empty_share"]]
        st.dataframe(
            table, hide_index=True, width="stretch",
            column_config={
                "column": st.column_config.TextColumn("Column"),
                "score": st.column_config.ProgressColumn("Signal", min_value=0.0, max_value=1.0, format="%.3f"),
                "signal": st.column_config.TextColumn("Reading"),
                "kind": st.column_config.TextColumn("Type"),
                "empty_share": st.column_config.NumberColumn("Empty", format="percent"),
            },
            height=min(38 + 35 * len(table), 420),
        )
        if weak:
            st.caption(f"{weak} column{'s show' if weak != 1 else ' shows'} little or no signal on "
                       f"{'their' if weak != 1 else 'its'} own.")


def render_history(result, name: str, sha256: str, size: int, token: str) -> None:
    """Saved runs of this dataset, what changed since the last export, and a button to save this run."""
    key = history.dataset_key(name)
    try:
        entries = history.load(name)
    except OSError as exc:
        st.caption(f"History is unavailable: {exc}")
        return
    label = f"History of \"{key}\"" + (f" ({len(entries)} saved run{'s' if len(entries) != 1 else ''})" if entries else "")
    with st.expander(label, icon=":material/history:"):
        current = history.make_entry(result, name, sha256, size)
        if st.button("Save this check to history", icon=":material/bookmark_add:", key=f"history_save_{token}",
                     help="Stores the verdict, counts, finding types and the file's SHA-256 on this computer. "
                          "No data values are stored."):
            try:
                path = history.save(current)
                entries = history.load(name)
                st.success(f"Saved to {path}")
            except OSError as exc:
                st.error(f"Could not save the history: {exc}")

        same = [e for e in entries if e.get("sha256") == sha256]
        earlier = [e for e in entries if e.get("sha256") != sha256]
        if same:
            st.caption(f"This exact file was saved on {same[-1]['checked_at'][:16].replace('T', ' ')} UTC.")
        if earlier:
            prev = earlier[-1]
            d = history.diff(prev, current)
            when = prev["checked_at"][:16].replace("T", " ")
            st.markdown(f"**Compared with the previous export** ({prev['file']}, {prev['rows']:,} rows, "
                        f"saved {when} UTC; now {result.n_rows:,} rows)")
            if not any(d.values()):
                st.markdown("- Same findings as before.")
            for f in d["new"]:
                st.markdown(f"- :red[**New**] {f['title']}")
            for f in d["resolved"]:
                st.markdown(f"- :green[**Resolved**] {f['title']}")
            for f in d["changed"]:
                st.markdown(f"- **Changed** {f['title']} ({f['before']:,} → {f['after']:,})")
        elif not same:
            st.caption("No earlier runs of this dataset are saved. Save this one to compare the next export with it.")

        if entries:
            table = pd.DataFrame([{
                "Saved (UTC)": e["checked_at"][:16].replace("T", " "),
                "File": e["file"],
                "Rows": e["rows"],
                "Verdict": e["verdict"],
                "Blocking": e["counts"].get(BLOCKING, 0),
                "Warnings": e["counts"].get(WARNING, 0),
                "SHA-256": e["sha256"][:12],
            } for e in reversed(entries)])
            st.dataframe(table, hide_index=True, width="stretch", height=min(38 + 35 * len(table), 280))
            if len(entries) >= 2:
                trend = pd.DataFrame({"Blocking": [e["counts"].get(BLOCKING, 0) for e in entries],
                                      "Warnings": [e["counts"].get(WARNING, 0) for e in entries]},
                                     index=[e["checked_at"][:16].replace("T", " ") for e in entries])
                st.caption("Findings per saved run")
                st.line_chart(trend, height=180, color=["#B42318", "#B54708"])
        st.caption(f"Stored on this computer in {history.history_dir()}. Only summaries are kept, never data values.")
