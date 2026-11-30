"""
Check a dataset: readiness verdict first, then preview, column profile and charts.
The uploaded file is only read; nothing in it is changed.
"""

import math
import altair as alt
import pandas as pd
import streamlit as st

from styles.theme import ICONS
from ui.state import (
    KEY_SINGLE_DELIM_RADIO,
    KEY_SINGLE_DECIMAL_SEP,
    KEY_SINGLE_MAIN_UPLOADER,
    KEY_SINGLE_FILTER_SPACE_ONLY,
    KEY_SINGLE_FILTER_DUPLICATES,
    KEY_SINGLE_NUM_INSPECT_COL,
    KEY_SINGLE_CAT_SEL,
    KEY_SINGLE_CAT_NUM_SEL,
)
from ui.cache import (
    load_csv,
    cached_dataset_overview_metrics,
    cached_column_quality_profile,
    cached_numeric_column_summary,
    cached_categorical_summary,
    cached_space_only_rows,
    cached_duplicate_rows,
)
from ui.readiness import render_readiness
from ui.components import (
    render_section_banner,
    render_file_meta_pills,
    render_empty_state,
    render_delimiter_fix,
    file_token,
    DemoFile,
)
from core.parsing import detect_delimiter, suggest_better_delimiter, SUPPORTED_EXTENSIONS
from core.profiling import is_numeric_column, get_histogram_spec


def render_single_explorer() -> None:
    """Render the Check a dataset page."""
    # 1. Workspace Section Banner
    render_section_banner("Check a dataset", ICONS["explorer"], "")

    # 2. Main Workspace Upload Settings Card
    with st.container(key="upload_card"):
        st.markdown("""
        <div class="datascope-card-header">
            <div class="datascope-card-badge">Step 1 · Add a file</div>
            <div class="datascope-card-title">Choose a file</div>
            <div class="datascope-card-subtitle">CSV, Parquet or Excel (.xlsx), up to 200 MB. For CSV, separator and encoding are detected for you; change them only if the preview looks wrong.</div>
        </div>
        """, unsafe_allow_html=True)

        up_cfg_col1, up_cfg_col2, up_cfg_col3 = st.columns([4.1, 2.1, 3.8], vertical_alignment="top")
        with up_cfg_col1:
            delimiter_choice = st.segmented_control(
                "Separator",
                options=["Comma", "Semicolon", "Tab", "Auto"],
                default="Auto",
                key=KEY_SINGLE_DELIM_RADIO,
                help="Auto detects comma, semicolon, tab or pipe from the file itself."
            )
            if not delimiter_choice:
                delimiter_choice = "Auto"

        with up_cfg_col2:
            decimal_choice = st.segmented_control(
                "Decimal separator",
                options=["Dot 1.5", "Comma 1,5"],
                default="Dot 1.5",
                key=KEY_SINGLE_DECIMAL_SEP,
                help="Only affects how numbers are read for statistics. The file is not changed."
            )
            if not decimal_choice:
                decimal_choice = "Dot 1.5"

        with up_cfg_col3:
            main_file = st.file_uploader(
                "CSV, Parquet or Excel file (up to 200 MB)",
                type=SUPPORTED_EXTENSIONS,
                key=KEY_SINGLE_MAIN_UPLOADER,
                help="The file is read on this computer and never changed."
            )
            if main_file is None:
                btn_d1, btn_d2 = st.columns([0.62, 0.38], vertical_alignment="center")
                with btn_d1:
                    if st.button("Try sample data", key="btn_load_demo_single", help="Try the explorer with a pre-loaded customer churn dataset"):
                        st.session_state["use_demo_single"] = True
                        st.rerun()
                with btn_d2:
                    if st.session_state.get("use_demo_single", False):
                        if st.button("Reset", key="btn_clear_demo_single"):
                            st.session_state["use_demo_single"] = False
                            st.rerun()
            else:
                st.session_state["use_demo_single"] = False

    active_file = main_file
    if active_file is None and st.session_state.get("use_demo_single", False):
        import os
        sample_path = os.path.join("samples", "customer_churn_features.csv")
        if not os.path.exists(sample_path):
            sample_path = "M3C4_BEFORE.csv"
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                active_file = DemoFile("customer_churn_features.csv", f.read())

    active_delim_choice = delimiter_choice
    active_dec_choice = decimal_choice

    if active_file is None:
        render_empty_state("Add a CSV, Parquet or Excel file above, or click 'Load sample dataset' to preview quality checks.")
    else:
        if isinstance(active_file, DemoFile):
            st.caption("Active data: **customer_churn_features.csv** (Sample dataset · 50 records · 9 features). Upload a file above to inspect your own data.")

        active_bytes = active_file.getvalue()

        # Resolve delimiter
        is_auto = False
        if "Auto" in active_delim_choice:
            delim_char = detect_delimiter(active_bytes)
            is_auto = True
        elif "Tab" in active_delim_choice:
            delim_char = "\t"
        elif "Semicolon" in active_delim_choice:
            delim_char = ";"
        else:
            delim_char = ","

        decimal_sep = "," if "Comma" in str(active_dec_choice) else "."

        parse_res = load_csv(active_bytes, delimiter=delim_char, name=active_file.name)
        df, parse_error, encoding = parse_res.df, parse_res.error, parse_res.encoding

        if parse_error:
            st.error(f"The file could not be read. {parse_error}")
        elif df is None or len(df) == 0:
            st.warning("The file has a header but no data rows.")
        else:
            # A wrong delimiter does not fail - it silently yields one column.
            if len(df.columns) == 1:
                fix = suggest_better_delimiter(active_bytes, delim_char)
                if fix:
                    render_delimiter_fix(fix, delim_char, KEY_SINGLE_DELIM_RADIO, file_token(active_bytes))

            if encoding == "latin-1":
                st.warning("This file was read as Latin-1, not UTF-8. Check that accented text looks right.")

            # Active Dataset Metadata Pill Row
            render_file_meta_pills(active_file.name, encoding, active_bytes, df, delim_char, auto_detected=is_auto)

            # Connected Visual Flow Bridge
            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Readiness: roles, verdict, issues, report.
            render_readiness(df, active_bytes, delim_char, active_file.name, encoding,
                             decimal_sep, file_token(active_bytes))

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Preview
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Data</div>
                <div class="datascope-card-title">Preview</div>
                <div class="datascope-card-subtitle">First 100 rows, exactly as written in the file (leading zeros kept).</div>
            </div>
            """, unsafe_allow_html=True)

            filter_c1, filter_c2, filter_c3 = st.columns([1.6, 1.5, 2.9], vertical_alignment="center")
            with filter_c1:
                show_space_only = st.checkbox(
                    "Space-only cells",
                    key=KEY_SINGLE_FILTER_SPACE_ONLY,
                    help="Show only rows containing cells with whitespace only"
                )
            with filter_c2:
                show_duplicates = st.checkbox(
                    "Duplicate rows",
                    key=KEY_SINGLE_FILTER_DUPLICATES,
                    help="Show only duplicate rows across the dataset"
                )
            with filter_c3:
                search_query = st.text_input("Search rows", placeholder="Search rows…", label_visibility="collapsed")

            # Apply filters
            if show_space_only:
                preview_df = cached_space_only_rows(active_bytes, delimiter=delim_char, name=active_file.name)
                st.caption(f"{len(preview_df):,} rows have a cell containing only spaces.")
            elif show_duplicates:
                preview_df = cached_duplicate_rows(active_bytes, delimiter=delim_char, name=active_file.name)
                st.caption(f"{len(preview_df):,} rows are duplicated (every copy shown).")
            else:
                preview_df = df

            if search_query.strip():
                q = search_query.strip().lower()
                match_mask = preview_df.map(lambda x: q in str(x).lower()).any(axis=1)
                preview_df = preview_df[match_mask]
                st.caption(f"{len(preview_df):,} matching rows.")

            st.dataframe(preview_df.head(100), width="stretch")

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Column Quality Breakdown
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Columns</div>
                <div class="datascope-card-title">Column profile</div>
                <div class="datascope-card-subtitle">Type, empty cells and cells containing only spaces, for every column.</div>
            </div>
            """, unsafe_allow_html=True)

            quality_df = cached_column_quality_profile(active_bytes, delimiter=delim_char, decimal_separator=decimal_sep, name=active_file.name)
            st.dataframe(quality_df, width="stretch", hide_index=True)

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Numerical Analysis & Visualizations
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Numbers</div>
                <div class="datascope-card-title">Numeric columns</div>
                <div class="datascope-card-subtitle">Summary statistics and the distribution of one column.</div>
            </div>
            """, unsafe_allow_html=True)

            # Same >= 95% rule as is_numeric_column, read from the cached quality profile
            # instead of re-parsing every column on every redraw.
            numeric_types = {"Integer", "Decimal / Float"}
            numeric_candidates = [
                col for col, kind in zip(quality_df["Column Name"], quality_df["Data Type"]) if kind in numeric_types
            ]

            is_dark = getattr(st.context.theme, "type", "light") == "dark"
            chart_bar_color = "#27D58B" if is_dark else "#4338CA"
            cat_bar_color = "#19E8C8" if is_dark else "#7C3AED"
            # Chart chrome follows the active theme: a clear title, a muted
            # subtitle, quiet axes, and labels truncated rather than overflowing.
            axis_label_color = "#9DB3A8" if is_dark else "#4A5568"
            axis_title_color = "#EAF5EF" if is_dark else "#0B1020"
            subtitle_color = "#8DA197" if is_dark else "#64748B"
            axis_grid_color = "rgba(39,213,139,0.10)" if is_dark else "rgba(15,23,42,0.08)"
            chart_font = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif'

            def chart_axis(label_angle: int = 0, label_limit: int = 150, fmt=None) -> alt.Axis:
                """Axis styling bound to the active Streamlit theme."""
                kwargs = dict(
                    labelColor=axis_label_color, titleColor=axis_label_color, gridColor=axis_grid_color,
                    gridDash=[2, 4], domain=False, ticks=False, labelFontSize=11, titleFontSize=11,
                    titleFontWeight=600, titlePadding=12, labelPadding=6, labelAngle=label_angle,
                    labelLimit=label_limit, titleLimit=360, labelOverlap=True,
                )
                if fmt:
                    kwargs["format"] = fmt
                if fmt == ",d":
                    kwargs["tickMinStep"] = 1  # counts: never show 0.2-step ticks rounded to 0,0,1,1
                return alt.Axis(**kwargs)

            def finish_chart(chart, title: str, subtitle: str):
                """Apply the shared title hierarchy and quiet chart frame."""
                return (
                    chart.properties(
                        height=300,
                        title=alt.TitleParams(
                            text=title, subtitle=subtitle, anchor="start", color=axis_title_color,
                            subtitleColor=subtitle_color, fontSize=14, fontWeight=600,
                            subtitleFontSize=11.5, subtitlePadding=4, offset=18, limit=900,
                        ),
                    )
                    .configure(font=chart_font)
                    .configure_view(strokeOpacity=0)
                )

            if not numeric_candidates:
                st.caption("No predominantly numeric columns detected in this dataset (>= 95% threshold).")
            else:
                sel_num_col = st.selectbox(
                    "Column",
                    options=numeric_candidates,
                    key=KEY_SINGLE_NUM_INSPECT_COL
                )
                stats = cached_numeric_column_summary(
                    active_bytes,
                    delimiter=delim_char,
                    col_name=sel_num_col,
                    decimal_separator=decimal_sep,
                    name=active_file.name
                )
                if stats:
                    skipped_count = stats.get("skipped_non_numeric_count", 0)
                    if skipped_count > 0:
                        st.warning(
                            f"⚠️ **{skipped_count} non-numeric cell(s)** were skipped in column '{sel_num_col}' "
                            f"during statistical calculation (non-numeric cells ignored; raw table data preserved)."
                        )

                    ns_col1, ns_col2, ns_col3, ns_col4, ns_col5, ns_col6, ns_col7 = st.columns(7)
                    with ns_col1:
                        st.metric("Count", f"{stats['valid_count']:,}")
                    with ns_col2:
                        st.metric("Mean", f"{stats['mean']:,.2f}")
                    with ns_col3:
                        st.metric("Std. deviation", f"{stats['std']:,.2f}")
                    with ns_col4:
                        st.metric("Median", f"{stats['median']:,.2f}")
                    with ns_col5:
                        st.metric("IQR", f"{stats['iqr']:,.2f}")
                    with ns_col6:
                        st.metric("Outliers (1.5 × IQR)", f"{stats['outlier_count']:,}")
                    with ns_col7:
                        st.metric("Not numbers", f"{skipped_count:,}")

                    # Distribution Chart per Histogram Rules
                    hist_spec = get_histogram_spec(stats["numeric_series"])
                    chart_data = pd.DataFrame({"value": stats["numeric_series"]})

                    if hist_spec["mode"] == "discrete":
                        chart_data["value"] = chart_data["value"].astype(int)
                        hist_chart = finish_chart(
                            alt.Chart(chart_data)
                            .mark_bar(color=chart_bar_color, cornerRadiusEnd=4)
                            .encode(
                                x=alt.X(field="value", type="ordinal", sort="ascending",
                                        title=sel_num_col, axis=chart_axis()),
                                y=alt.Y("count()", title="Rows", axis=chart_axis(fmt=",d")),
                                tooltip=[alt.Tooltip(field="value", type="ordinal", title="Value"),
                                         alt.Tooltip("count()", title="Rows", format=",d")],
                            ),
                            f"Distribution of {sel_num_col}",
                            "One bar per distinct value · number of rows",
                        )
                    else:
                        num_bins = hist_spec["bins"]
                        hist_chart = finish_chart(
                            alt.Chart(chart_data)
                            .mark_bar(color=chart_bar_color, cornerRadiusEnd=4)
                            .encode(
                                x=alt.X(field="value", type="quantitative", bin=alt.Bin(maxbins=num_bins),
                                        title=sel_num_col, axis=chart_axis(fmt=",.4~g")),
                                y=alt.Y("count()", title="Rows", axis=chart_axis(fmt=",d")),
                                tooltip=[alt.Tooltip(field="value", type="quantitative",
                                                     bin=alt.Bin(maxbins=num_bins), title="Range", format=",.4~g"),
                                         alt.Tooltip("count()", title="Rows", format=",d")],
                            ),
                            f"Distribution of {sel_num_col}",
                            f"{num_bins} equal-width bins · number of rows",
                        )
                    st.altair_chart(hist_chart, width="stretch")

            st.markdown('<div class="datascope-flow-connector"><span class="datascope-flow-pip"></span></div>', unsafe_allow_html=True)

            # Categorical Aggregation & Category Totals
            st.markdown("""
            <div class="datascope-card-header">
                <div class="datascope-card-badge">Categories</div>
                <div class="datascope-card-title">Totals by category</div>
                <div class="datascope-card-subtitle">Row counts or sums per category. Columns with a different value in almost every row are left out.</div>
            </div>
            """, unsafe_allow_html=True)

            # Grouping by a column that differs in almost every row (an ID, a
            # name, a price) gives one bar per row, which says nothing.
            n_rows = len(df)
            cat_options = [c for c in df.columns
                           if df[c].nunique(dropna=False) <= 1000
                           and (n_rows < 20 or df[c].nunique(dropna=False) <= 0.5 * n_rows)] or list(df.columns)
            cat_c1, cat_c2 = st.columns(2)
            with cat_c1:
                selected_cat = st.selectbox("Group by", options=cat_options, key=KEY_SINGLE_CAT_SEL)
            with cat_c2:
                num_opts = ["(Record Count)"] + list(df.columns)
                selected_num = st.selectbox("Measure", options=num_opts, key=KEY_SINGLE_CAT_NUM_SEL)

            num_col_param = None if selected_num == "(Record Count)" else selected_num
            cat_summary = cached_categorical_summary(
                active_bytes,
                delimiter=delim_char,
                category_col=selected_cat,
                numeric_col=num_col_param,
                decimal_separator=decimal_sep,
                name=active_file.name
            )

            if not cat_summary.empty:
                val_col = cat_summary.columns[1]
                top_cats = cat_summary.head(20)
                is_count = num_col_param is None
                metric_label = "Records" if is_count else f"Sum of {num_col_param}"

                bar_chart = finish_chart(
                    alt.Chart(top_cats)
                    .mark_bar(color=cat_bar_color, cornerRadiusEnd=4)
                    .encode(
                        # field=/type= instead of "name:N" shorthand: a column named
                        # "a:b" or "user.id" is otherwise parsed as an encoding type
                        # or a nested field path and the chart raises or renders empty.
                        x=alt.X(field=selected_cat, type="nominal", sort="-y", title=selected_cat,
                                axis=chart_axis(label_angle=-35, label_limit=120)),
                        y=alt.Y(field=val_col, type="quantitative", title=metric_label,
                                axis=chart_axis(fmt=",d" if is_count else ",.2~f")),
                        # Short tooltip labels: a long column name must never become
                        # the tooltip's heading.
                        tooltip=[alt.Tooltip(field=selected_cat, type="nominal", title="Category"),
                                 alt.Tooltip(field=val_col, type="quantitative", title=metric_label,
                                             format=",d" if is_count else ",.2f")],
                    ),
                    f"Top {len(top_cats)} categories by {metric_label.lower()}",
                    f"Grouped by {selected_cat}",
                )
                st.altair_chart(bar_chart, width="stretch")

                st.markdown(f"""
                <div class="datascope-subhead">
                    <span class="datascope-subhead-title">Exact totals</span>
                    <span class="datascope-subhead-meta">{len(cat_summary):,} groups</span>
                    <span class="datascope-subhead-meta">sorted by {metric_label.lower()}</span>
                </div>
                """, unsafe_allow_html=True)
                st.dataframe(
                    cat_summary,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        val_col: st.column_config.NumberColumn(
                            metric_label, format="localized"),
                    },
                )
