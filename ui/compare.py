"""
Compare versions: what changed between a previous and a new file.
Comparative schema diffing, missingness shift tracking, and non-positional record matching.
Strict Zero Mutation Guarantee | Pure In-Memory Operations
"""

import streamlit as st
import pandas as pd

from styles.theme import ICONS
from ui.state import (
    KEY_COMPARE_BEFORE_FILE,
    KEY_COMPARE_AFTER_FILE,
    KEY_COMPARE_DELIM_RADIO,
    KEY_COMPARE_ID_COL,
    KEY_COMPARE_STATUS_FILTER,
)
from ui.cache import (
    load_csv,
    cached_compare_dataset_structures,
    cached_missing_values_comparison,
    cached_validate_id_column,
    cached_compare_records,
)
from ui.components import render_section_banner, render_empty_state, render_delimiter_fix, file_token, DemoFile
from core.parsing import detect_delimiter, suggest_better_delimiter, SUPPORTED_EXTENSIONS
from core.comparison import (
    check_identical_datasets,
    prepare_diff_export_csv,
    build_diff_filename,
)
from core.report import build_comparison_audit_report, build_report_filename
from ui.version_gate import render_version_gate


def render_compare_workspace() -> None:
    """Render the Compare versions page."""
    # 1. Section Banner
    render_section_banner("Compare versions", ICONS["comparator"], "")

    # 2. Ingestion: Two Connected Asymmetric Upload Areas
    up_col1, up_col2 = st.columns(2)
    with up_col1:
        with st.container(key="before_card"):
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Previous version</div>
                <div class="datascope-card-title">Previous file</div>
                <div class="datascope-card-subtitle">The version you compare against.</div>
            </div>
            """, unsafe_allow_html=True)
            before_file = st.file_uploader(
                "First file: CSV, Parquet or Excel (up to 200 MB)",
                type=SUPPORTED_EXTENSIONS,
                key=KEY_COMPARE_BEFORE_FILE,
                help="Select the earlier or baseline version of your dataset."
            )

    with up_col2:
        with st.container(key="after_card"):
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge datascope-card-badge-candidate">New version</div>
                <div class="datascope-card-title">New file</div>
                <div class="datascope-card-subtitle">The version checked for added, removed and changed rows and columns.</div>
            </div>
            """, unsafe_allow_html=True)
            after_file = st.file_uploader(
                "Second file: CSV, Parquet or Excel (up to 200 MB)",
                type=SUPPORTED_EXTENSIONS,
                key=KEY_COMPARE_AFTER_FILE,
                help="Select the updated or modified version of your dataset."
            )

    if before_file is not None or after_file is not None:
        st.session_state["use_demo_compare"] = False

    if (before_file is None or after_file is None) and st.session_state.get("use_demo_compare", False):
        import os
        b_p = os.path.join("samples", "customer_churn_features.csv")
        a_p = os.path.join("samples", "customer_churn_v2_engineered.csv")
        if not (os.path.exists(b_p) and os.path.exists(a_p)):
            b_p, a_p = "M3C4_BEFORE.csv", "M3C4_AFTER.csv"
        if os.path.exists(b_p) and os.path.exists(a_p):
            with open(b_p, "rb") as f:
                before_file = DemoFile("customer_churn_features.csv", f.read())
            with open(a_p, "rb") as f:
                after_file = DemoFile("customer_churn_v2_engineered.csv", f.read())

    if before_file is None or after_file is None:
        col_demo_c, _ = st.columns([0.45, 0.55])
        with col_demo_c:
            if st.button("Load sample comparison", key="btn_load_demo_compare", help="Compare two versions of a customer churn dataset"):
                st.session_state["use_demo_compare"] = True
                st.rerun()
        render_empty_state("Add the previous and the new version of a file above to see what changed, or click 'Load sample comparison' to preview version differences.")
    else:
        if isinstance(before_file, DemoFile):
            d_col1, d_col2 = st.columns([0.8, 0.2], vertical_alignment="center")
            with d_col1:
                st.caption("Comparing sample versions: **customer_churn_features.csv** vs **customer_churn_v2_engineered.csv** (50 records · schema evolution). Upload files above to inspect your own data.")
            with d_col2:
                if st.button("Reset", key="btn_clear_demo_compare"):
                    st.session_state["use_demo_compare"] = False
                    st.rerun()

        # Delimiter Selection
        b_bytes = before_file.getvalue()
        a_bytes = after_file.getvalue()

        cmp_delim_col, _ = st.columns([2.5, 3.5])
        with cmp_delim_col:
            cmp_delim_choice = st.segmented_control(
                "Select delimiter",
                options=["Comma", "Semicolon", "Tab", "Auto"],
                default="Comma",
                key=KEY_COMPARE_DELIM_RADIO,
                help="Select delimiter used in comparison: Comma, Semicolon, Tab, or Auto."
            )
            if not cmp_delim_choice:
                cmp_delim_choice = "Comma"

        if cmp_delim_choice == "Auto":
            cmp_delim = detect_delimiter(b_bytes)
            delim_note = f"'{cmp_delim}' [Auto-detected from baseline]"
        elif cmp_delim_choice == "Tab":
            cmp_delim = "\t"
            delim_note = r"'\t' (Tab)"
        elif cmp_delim_choice == "Semicolon":
            cmp_delim = ";"
            delim_note = "';' (Semicolon)"
        else:
            cmp_delim = ","
            delim_note = "',' (Comma)"

        st.caption(f"Active comparison delimiter: **{delim_note}**")

        # Parse Datasets
        b_res = load_csv(b_bytes, delimiter=cmp_delim, name=before_file.name)
        a_res = load_csv(a_bytes, delimiter=cmp_delim, name=after_file.name)
        b_df, b_err, b_enc = b_res.df, b_res.error, b_res.encoding
        a_df, a_err, a_enc = a_res.df, a_res.error, a_res.encoding

        if b_err:
            st.error(f"Previous file could not be read: {b_err}")
        elif a_err:
            st.error(f"New file could not be read: {a_err}")
        elif b_df is None or a_df is None:
            st.error("Failed to parse one or both comparison datasets.")
        else:
            for label, frame, raw in (("The previous file", b_df, b_bytes), ("The new file", a_df, a_bytes)):
                if len(frame.columns) == 1:
                    fix = suggest_better_delimiter(raw, cmp_delim)
                    if fix:
                        render_delimiter_fix(fix, cmp_delim, KEY_COMPARE_DELIM_RADIO, file_token(raw), label)

            if b_enc == "latin-1":
                st.warning(f"Previous file ({before_file.name}) was read as Latin-1, not UTF-8. Check that accented text looks right.")
            if a_enc == "latin-1":
                st.warning(f"New file ({after_file.name}) was read as Latin-1, not UTF-8. Check that accented text looks right.")

            # Connected Visual Direction Banner
            st.markdown(f"""
            <div class="datascope-direction-bar">
                <div class="datascope-direction-left">
                    <span class="datascope-direction-badge">DIRECTION</span>
                    <strong class="datascope-direction-title">{before_file.name} ({(b_enc or 'UNKNOWN').upper()}) <span class="datascope-direction-arrow">➔</span> {after_file.name} ({(a_enc or 'UNKNOWN').upper()})</strong>
                </div>
                <div class="datascope-direction-meta">
                    BASELINE: <strong class="datascope-direction-count">{len(b_df):,}</strong> rows • MODIFIED: <strong class="datascope-direction-count">{len(a_df):,}</strong> rows
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Verdict first: can the second file be used?
            gate_id = render_version_gate(
                b_df, a_df, b_bytes, a_bytes, before_file.name, after_file.name,
                cmp_delim, b_enc, a_enc, file_token(b_bytes) + file_token(a_bytes),
            )

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Structural Comparison Calculations
            struct = cached_compare_dataset_structures(
                b_bytes,
                a_bytes,
                delimiter=cmp_delim,
                before_name=before_file.name,
                after_name=after_file.name
            )

            # Summary Dashboard (3 Metrics: Rows, Columns, Missing Cells)
            sm_col1, sm_col2, sm_col3 = st.columns(3)
            with sm_col1:
                st.metric(
                    label="Rows (new version)",
                    value=f"{struct['after_rows']:,}",
                    delta=f"{struct['delta_rows']:+,}",
                    delta_color="normal",
                    help=f"Previous: {struct['before_rows']:,} rows · New: {struct['after_rows']:,} rows"
                )
                st.caption(f"Previous: **{struct['before_rows']:,}**")
            with sm_col2:
                st.metric(
                    label="Columns (new version)",
                    value=f"{struct['after_cols']:,}",
                    delta=f"{struct['delta_cols']:+,}",
                    delta_color="normal",
                    help=f"Previous: {struct['before_cols']:,} columns · New: {struct['after_cols']:,} columns"
                )
                st.caption(f"Previous: **{struct['before_cols']:,}**")
            with sm_col3:
                # More empty cells is worse, so the delta colour is inverted.
                st.metric(
                    label="Empty cells (new version)",
                    value=f"{struct['after_missing']:,}",
                    delta=f"{struct['delta_missing']:+,}",
                    delta_color="inverse",
                    help=f"Previous: {struct['before_missing']:,} empty cells · New: {struct['after_missing']:,} empty cells"
                )
                st.caption(f"Previous: **{struct['before_missing']:,}**")

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Schema Differences Section
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Columns</div>
                <div class="datascope-card-title">Column changes</div>
                <div class="datascope-card-subtitle">Columns added, removed or kept between the two versions.</div>
            </div>
            """, unsafe_allow_html=True)

            sc_col1, sc_col2, sc_col3 = st.columns(3)
            with sc_col1:
                st.markdown(f"**Added Columns ({len(struct['added_cols'])})**")
                if struct["added_cols"]:
                    for col in struct["added_cols"]:
                        st.markdown(f"- :green[**+ {col}**]")
                else:
                    st.caption("No columns added.")

            with sc_col2:
                st.markdown(f"**Removed Columns ({len(struct['removed_cols'])})**")
                if struct["removed_cols"]:
                    for col in struct["removed_cols"]:
                        st.markdown(f"- :red[**- {col}**]")
                else:
                    st.caption("No columns removed.")

            with sc_col3:
                st.markdown(f"**Common Columns ({len(struct['common_cols'])})**")
                st.caption(f"{len(struct['common_cols'])} column(s) shared across both versions.")

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Missing-Value Alignment Table Section
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Empty cells</div>
                <div class="datascope-card-title">Empty cells by column</div>
                <div class="datascope-card-subtitle">For columns in both versions: how many cells are empty in each.</div>
            </div>
            """, unsafe_allow_html=True)

            missing_comp_df = cached_missing_values_comparison(
                b_bytes,
                a_bytes,
                delimiter=cmp_delim,
                common_cols=tuple(struct["common_cols"]),
                before_name=before_file.name,
                after_name=after_file.name
            )
            st.dataframe(missing_comp_df, width="stretch", hide_index=True)

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Record Matching Engine
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Rows</div>
                <div class="datascope-card-title">Row changes</div>
                <div class="datascope-card-subtitle">Rows are matched by an ID column (exact text, leading zeros kept), so row order does not matter.</div>
            </div>
            """, unsafe_allow_html=True)

            # Candidate ID columns: common columns first, followed by file-specific columns
            candidate_id_cols = list(dict.fromkeys(struct["common_cols"] + list(b_df.columns) + list(a_df.columns)))

            if not candidate_id_cols:
                st.warning("The two files share no column names, so rows cannot be matched.")
            else:
                if gate_id in candidate_id_cols and KEY_COMPARE_ID_COL not in st.session_state:
                    st.session_state[KEY_COMPARE_ID_COL] = gate_id
                id_col = st.selectbox(
                    "Select unique ID column for record matching:",
                    options=candidate_id_cols,
                    key=KEY_COMPARE_ID_COL,
                    help="Choose an identifier that uniquely identifies records in both datasets."
                )

                is_valid_id, id_err = cached_validate_id_column(
                    b_bytes,
                    a_bytes,
                    delimiter=cmp_delim,
                    id_col=id_col,
                    before_name=before_file.name,
                    after_name=after_file.name
                )

                if not is_valid_id:
                    st.warning(f"**Record matching is unavailable for column `{id_col}`** because:\n\n{id_err}")

                    # Offer Audit Report export even when record matching is unavailable
                    report_filename = build_report_filename(before_file.name, after_file.name)
                    md_report = build_comparison_audit_report(
                        before_name=before_file.name,
                        after_name=after_file.name,
                        before_bytes=b_bytes,
                        after_bytes=a_bytes,
                        before_encoding=b_enc,
                        after_encoding=a_enc,
                        delimiter=cmp_delim,
                        structure_diff=struct,
                        missingness_df=missing_comp_df,
                        record_results=None,
                    )
                    st.download_button(
                        label="Download report (.md)",
                        data=md_report.encode("utf-8"),
                        file_name=report_filename,
                        mime="text/markdown",
                        help="Download structured Markdown comparison audit report."
                    )
                else:
                    rec_results = cached_compare_records(
                        b_bytes,
                        a_bytes,
                        delimiter=cmp_delim,
                        id_col=id_col,
                        before_name=before_file.name,
                        after_name=after_file.name
                    )

                    if rec_results.get("whitespace_warning"):
                        st.warning(rec_results["whitespace_warning"])

                    # 4 Record Metrics (Premium Metric Tiles)
                    r_col1, r_col2, r_col3, r_col4 = st.columns(4)
                    with r_col1:
                        st.metric("Added Records", f"{rec_results['added_count']:,}")
                    with r_col2:
                        st.metric("Removed Records", f"{rec_results['removed_count']:,}")
                    with r_col3:
                        st.metric("Changed Records", f"{rec_results['changed_count']:,}")
                    with r_col4:
                        st.metric("Unchanged Records", f"{rec_results['unchanged_count']:,}")

                    # Check for True Identical Datasets
                    if check_identical_datasets(b_df, a_df, rec_results):
                        st.success("The two files are identical: no rows added, removed or changed.")

                    # Filterable Record Comparison Table
                    diff_df = rec_results["diff_dataframe"]
                    if not diff_df.empty:
                        rf_col1, rf_col2 = st.columns([3, 3], vertical_alignment="center")
                        with rf_col1:
                            status_filter = st.radio(
                                "Filter records by status:",
                                options=["All", "Changed", "Added", "Removed", "Unchanged"],
                                index=0,
                                horizontal=True,
                                key=KEY_COMPARE_STATUS_FILTER
                            )
                        with rf_col2:
                            show_cell_diffs = st.checkbox(
                                "Show only changed cells (previous → new)",
                                value=True,
                                key="compare_show_cell_diffs",
                                help="Display exact before and after field modifications."
                            )

                        display_diff_df = diff_df.copy()
                        if status_filter != "All":
                            display_diff_df = display_diff_df[display_diff_df["Raw Status"] == status_filter]

                        if show_cell_diffs:
                            table_cols = ["Record ID", "Status", "Changed Columns", "Field Modifications"]
                        else:
                            table_cols = ["Record ID", "Status", "Changed Columns"]

                        total_diff_rows = len(display_diff_df)
                        if total_diff_rows > 5000:
                            st.info(f"Showing 5,000 of {total_diff_rows:,} rows — download the CSV for all")
                            render_diff = display_diff_df.head(5000)[table_cols]
                        else:
                            render_diff = display_diff_df[table_cols]

                        st.dataframe(render_diff, width="stretch", hide_index=True)

                        # Export Actions: CSV Diff & Markdown Audit Report
                        st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)
                        dl_col1, dl_col2 = st.columns(2)

                        with dl_col1:
                            export_filename = build_diff_filename(before_file.name, after_file.name)
                            csv_export = prepare_diff_export_csv(diff_df)
                            st.download_button(
                                label="Download Record Differences (CSV)",
                                data=csv_export,
                                file_name=export_filename,
                                mime="text/csv",
                                type="primary",
                                help="Export full record diffs with status badges and field modifications."
                            )
                            st.caption("Leading zeros are kept in the file. If Excel drops them, import via Data -> From Text and set columns to Text.")

                        with dl_col2:
                            report_filename = build_report_filename(before_file.name, after_file.name)
                            md_report = build_comparison_audit_report(
                                before_name=before_file.name,
                                after_name=after_file.name,
                                before_bytes=b_bytes,
                                after_bytes=a_bytes,
                                before_encoding=b_enc,
                                after_encoding=a_enc,
                                delimiter=cmp_delim,
                                structure_diff=struct,
                                missingness_df=missing_comp_df,
                                record_results=rec_results,
                            )
                            st.download_button(
                                label="Download report (.md)",
                                data=md_report.encode("utf-8"),
                                file_name=report_filename,
                                mime="text/markdown",
                                help="Download structured Markdown comparison audit report."
                            )
                            st.caption("Structured Markdown summary of schema, missingness shift, and record changes.")
