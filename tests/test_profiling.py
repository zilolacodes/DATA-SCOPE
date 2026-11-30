"""
Tests for core/profiling.py and single dataset explorer workflows.
Covers dataset overview metrics, quality profiles, numerical IQR summaries,
categorical aggregations, and row-level quality filters.
"""

import pytest
import pandas as pd
from core.parsing import parse_csv_file, detect_delimiter
from core.profiling import (
    get_dataset_overview_metrics,
    get_column_quality_profile,
    get_numeric_column_summary,
    get_categorical_summary,
    get_space_only_rows,
    get_duplicate_rows,
    is_numeric_column,
    infer_column_type,
    get_histogram_spec,
)
from streamlit.testing.v1 import AppTest


def test_dataset_overview_metrics_calculation():
    """Verify overview metrics calculate rows, columns, empty, space-only, and duplicates accurately."""
    df = pd.DataFrame({
        "id": ["1", "2", "3", "3"],
        "name": ["Alice", "", "   ", "Charlie"],
        "val": ["10", "20", "null", "30"],
    })
    metrics = get_dataset_overview_metrics(df)

    assert metrics["total_rows"] == 4
    assert metrics["total_cols"] == 3
    assert metrics["empty_nan_cells"] == 1   # "" in row 1
    assert metrics["space_only_cells"] == 1   # "   " in row 2
    assert metrics["duplicate_rows"] == 0     # no exact identical rows across all cols


def test_column_quality_profile_metrics():
    """Verify quality profiling outputs inferred types and accurate missing/space counts."""
    df = pd.DataFrame({
        "num": ["10", "20", "30", "40"],
        "mixed": ["Alice", "Bob", "", "   "],
    })
    prof = get_column_quality_profile(df)

    assert len(prof) == 2
    assert "Data Type" in prof.columns
    assert "Empty / NaN Count" in prof.columns
    assert "Space-Only Count" in prof.columns

    mixed_row = prof[prof["Column Name"] == "mixed"].iloc[0]
    assert mixed_row["Empty / NaN Count"] == 1
    assert mixed_row["Space-Only Count"] == 1


def test_numeric_summary_and_iqr_outliers():
    """Verify numerical stats, IQR bounds, and outlier detection."""
    df = pd.DataFrame({
        "vals": ["10", "12", "11", "13", "10", "1000"]  # 1000 is an outlier
    })
    stats = get_numeric_column_summary(df, "vals")

    assert stats is not None
    assert stats["valid_count"] == 6
    assert stats["outlier_count"] >= 1
    assert stats["median"] > 0
    assert stats["iqr"] > 0


def test_categorical_summary_aggregation():
    """Verify categorical summary calculates record counts and groupby sums."""
    df = pd.DataFrame({
        "dept": ["Engineering", "Sales", "Engineering", "Marketing"],
        "budget": ["100", "200", "300", "50"],
    })
    # Count aggregation
    cat_counts = get_categorical_summary(df, "dept")
    assert len(cat_counts) == 3
    eng_row = cat_counts[cat_counts["dept"] == "Engineering"].iloc[0]
    assert eng_row["Record Count"] == 2

    # Sum aggregation
    cat_sum = get_categorical_summary(df, "dept", "budget")
    eng_sum = cat_sum[cat_sum["dept"] == "Engineering"].iloc[0]
    assert eng_sum["Sum of budget"] == 400.0


def test_space_only_and_duplicate_row_filters():
    """Verify filtering rows containing space-only cells or duplicate rows."""
    df = pd.DataFrame({
        "id": ["1", "2", "3", "3"],
        "txt": ["A", "  ", "B", "B"],
    })
    sp_rows = get_space_only_rows(df)
    assert len(sp_rows) == 1
    assert sp_rows.iloc[0]["id"] == "2"

    dup_rows = get_duplicate_rows(df)
    assert len(dup_rows) == 2  # rows with id="3" and txt="B"


def test_delimiter_parsing_comma_vs_semicolon():
    """Verify comma and semicolon delimited files parse accurately with selected delimiter."""
    comma_bytes = b"a,b,c\n1,2,3\n4,5,6\n"
    semi_bytes = b"a;b;c;d\n1;2;3;4\n5;6;7;8\n"

    df_comma, err1 = parse_csv_file(comma_bytes, delimiter=",")
    assert err1 is None
    assert len(df_comma.columns) == 3

    df_semi, err2 = parse_csv_file(semi_bytes, delimiter=";")
    assert err2 is None
    assert len(df_semi.columns) == 4


def test_single_explorer_via_apptest(m3c4_before_bytes):
    """Verify Single Dataset Explorer end-to-end rendering via Streamlit AppTest."""
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()

    # Upload M3C4_BEFORE.csv
    at.file_uploader[0].upload("sample.csv", m3c4_before_bytes)
    at.run()

    # The readiness verdict replaces the old metric tiles.
    assert len(at.error) == 0
    html = " ".join(str(m.value) for m in at.markdown)
    assert "datascope-verdict" in html
    assert any(v in html for v in ("Not ready", "Ready with warnings", "Ready"))
    assert any(b.label == "Download report (HTML)" for b in at.get("download_button"))


def test_numeric_column_rule_95_percent_and_skipped_count():
    """Verify >=95% numeric rule, ignoring empty/space, and transparent skipped count."""
    # 1. 19 numeric + 1 string = 19/20 = 95% -> is_numeric True, skipped 1
    s_95 = pd.Series(["10"] * 19 + ["invalid_text"])
    is_num_95, skipped_95 = is_numeric_column(s_95)
    assert is_num_95 is True
    assert skipped_95 == 1
    assert infer_column_type(s_95) == "Integer"

    # 2. 18 numeric + 2 strings = 18/20 = 90% (<95%) -> is_numeric False, skipped 2
    s_90 = pd.Series(["10"] * 18 + ["err1", "err2"])
    is_num_90, skipped_90 = is_numeric_column(s_90)
    assert is_num_90 is False
    assert skipped_90 == 2
    assert infer_column_type(s_90) == "Mixed (Text / Numeric)"

    # 3. Empty and space-only cells must be ignored from denominator
    # 19 numbers, 1 string, 4 empty, 4 space-only -> total valid = 20 -> 19/20 = 95%
    s_with_spaces = pd.Series(["10"] * 19 + ["bad_cell", "", None, "   ", "  "])
    is_num_sp, skipped_sp = is_numeric_column(s_with_spaces)
    assert is_num_sp is True
    assert skipped_sp == 1

    # 4. All empty or whitespace -> False, skipped 0
    s_empty = pd.Series(["", "   ", None])
    is_num_emp, skipped_emp = is_numeric_column(s_empty)
    assert is_num_emp is False
    assert skipped_emp == 0
    assert infer_column_type(s_empty) == "Empty"

    # 5. Summary dictionary must contain skipped_non_numeric_count
    df = pd.DataFrame({"score": ["10", "20", "N/A_text", "30"]})
    summary = get_numeric_column_summary(df, "score")
    assert summary is not None
    assert summary["valid_count"] == 3
    assert summary["skipped_non_numeric_count"] == 1


def test_decimal_separator_stats_calculation_and_zero_mutation():
    """Verify comma decimal separator converts '1,5' -> 1.5 in stats only, preserving raw data."""
    raw_vals = ["1,5", "2,5", "3,0", "text_noise"]
    df = pd.DataFrame({"measure": raw_vals})

    # Stats calculation with comma decimal
    stats = get_numeric_column_summary(df, "measure", decimal_separator=",")
    assert stats is not None
    assert stats["valid_count"] == 3
    assert stats["skipped_non_numeric_count"] == 1
    # 1.5 + 2.5 + 3.0 = 7.0 / 3 = 2.3333333333333335
    assert pytest.approx(stats["mean"], 0.001) == 7.0 / 3.0
    assert stats["median"] == 2.5
    assert stats["min"] == 1.5
    assert stats["max"] == 3.0

    # ZERO MUTATION VERIFICATION: original DataFrame cells must remain unmodified strings with commas
    assert list(df["measure"]) == raw_vals
    assert df["measure"].iloc[0] == "1,5"

    # Categorical summary with decimal separator
    cat_df = pd.DataFrame({
        "group": ["A", "A", "B"],
        "cost": ["10,5", "20,5", "5,0"]
    })
    cat_res = get_categorical_summary(cat_df, category_col="group", numeric_col="cost", decimal_separator=",")
    a_row = cat_res[cat_res["group"] == "A"].iloc[0]
    assert a_row["Sum of cost"] == 31.0


def test_delimiter_options_tab_and_autodetect_sniffer():
    """Verify Tab and Auto-detect options via csv.Sniffer with fallback to comma."""
    tab_bytes = b"id\tname\tage\n1\tAlice\t30\n2\tBob\t25\n"
    semi_bytes = b"id;name;age\n1;Alice;30\n2;Bob;25\n"
    comma_bytes = b"id,name,age\n1,Alice,30\n2,Bob,25\n"

    # Direct sniffer test
    assert detect_delimiter(tab_bytes) == "\t"
    assert detect_delimiter(semi_bytes) == ";"
    assert detect_delimiter(comma_bytes) == ","
    # Fallback to comma on unparseable / unstructured bytes
    assert detect_delimiter(b"no_delimiters_here\nsecondline\n") == ","

    # Parse with auto-detect
    res_tab = parse_csv_file(tab_bytes, delimiter="Auto-detect")
    assert res_tab.error is None
    assert len(res_tab.df.columns) == 3
    assert res_tab.delimiter == "\t"

    res_semi = parse_csv_file(semi_bytes, delimiter="auto")
    assert res_semi.error is None
    assert len(res_semi.df.columns) == 3
    assert res_semi.delimiter == ";"

    # Explicit tab parsing
    res_tab_exp = parse_csv_file(tab_bytes, delimiter="\t")
    assert res_tab_exp.error is None
    assert res_tab_exp.df["name"].iloc[0] == "Alice"


def test_histogram_binning_strategy_discrete_vs_binned():
    """Verify discrete axis for <=30 unique integers, min(40, ceil(sqrt(n))) otherwise."""

    # Case 1: <= 30 unique integers -> discrete axis (one bar per value)
    s_discrete = pd.Series([1, 2, 2, 3, 4, 5, 5, 5, 6, 7])
    spec_d = get_histogram_spec(s_discrete)
    assert spec_d["mode"] == "discrete"
    assert spec_d["is_integer"] is True
    assert spec_d["unique_count"] == 7
    assert spec_d["bins"] == 7

    # Case 2: > 30 unique integers -> continuous binned axis
    s_many_ints = pd.Series(list(range(49)))  # 49 unique ints > 30
    spec_many = get_histogram_spec(s_many_ints)
    assert spec_many["mode"] == "binned"
    # bins = min(40, ceil(sqrt(49))) = 7
    assert spec_many["bins"] == 7

    # Case 3: Continuous float values -> binned axis even if count <= 30
    s_floats = pd.Series([1.1, 2.2, 3.3, 4.4, 5.5, 6.6])
    spec_f = get_histogram_spec(s_floats)
    assert spec_f["mode"] == "binned"
    assert spec_f["is_integer"] is False
    # bins = min(40, ceil(sqrt(6))) = 3
    assert spec_f["bins"] == 3

    # Case 4: Large dataset capped at 40 bins
    s_large = pd.Series(list(range(10000)))
    spec_large = get_histogram_spec(s_large)
    assert spec_large["mode"] == "binned"
    assert spec_large["bins"] == 40


def test_single_explorer_autodetect_and_decimal_separator_ui():
    """Verify Auto-detect delimiter and comma decimal separator end-to-end via AppTest."""
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()

    # Select Auto delimiter
    delim_ctrl = [c for c in at.segmented_control if c.key == "single_delim_radio"][0] if at.segmented_control else [r for r in at.radio if r.key == "single_delim_radio"][0]
    delim_val = [o for o in delim_ctrl.options if "Auto" in o][0]
    delim_ctrl.set_value(delim_val)
    at.run()

    # Semicolon-delimited CSV with comma decimals
    csv_data = b"val_dot;val_comma;category\n1.5;1,5;A\n2.5;2,5;B\n3.5;3,5;A\n"
    at.file_uploader[0].upload("sample_eu.csv", csv_data)
    at.run()

    assert len(at.error) == 0
    metric_labels = [m.label for m in at.metric]
    assert "Count" in metric_labels
    assert "Not numbers" in metric_labels

    # Switch decimal separator to comma 'Comma 1,5'
    dec_ctrl = [c for c in at.segmented_control if c.key == "single_decimal_sep"][0] if at.segmented_control else [r for r in at.radio if r.key == "single_decimal_sep"][0]
    dec_val = [o for o in dec_ctrl.options if "Comma" in o][0]
    dec_ctrl.set_value(dec_val)
    at.run()

    assert len(at.error) == 0


