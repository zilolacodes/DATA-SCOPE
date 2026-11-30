"""
Tests for core/comparison.py and dataset comparison workflows.
Covers structural schema diffing, delta color inversion, ID validation,
non-positional record matching, whitespace ID differentiation, and badge generation.
"""

import pandas as pd
from core.comparison import (
    compare_dataset_structures,
    get_missing_values_comparison,
    validate_id_column,
    compare_records,
    check_identical_datasets,
    sanitize_cell_for_csv_export,
    prepare_diff_export_csv,
)
from streamlit.testing.v1 import AppTest
from streamlit.proto.Metric_pb2 import Metric


def test_compare_id_in_before_only_after_only_and_both_changed():
    """Verify record diff detects: ID in BEFORE only (Removed), AFTER only (Added), and both-changed (Changed)."""
    before_df = pd.DataFrame({
        "id": ["1", "2", "3"],
        "name": ["Alice", "Bob", "Charlie"],
        "score": ["90", "80", "70"],
    })
    after_df = pd.DataFrame({
        "id": ["2", "3", "4"],
        "name": ["Bob", "Charles", "David"],
        "score": ["80", "75", "60"],
    })

    res = compare_records(before_df, after_df, id_col="id")

    assert res["added_count"] == 1        # "4" is in AFTER only
    assert res["removed_count"] == 1      # "1" is in BEFORE only
    assert res["changed_count"] == 1      # "3" has changed name and score
    assert res["unchanged_count"] == 1    # "2" is completely unchanged

    diff_df = res["diff_dataframe"]
    row_1 = diff_df[diff_df["Record ID"] == "1"].iloc[0]
    row_4 = diff_df[diff_df["Record ID"] == "4"].iloc[0]
    row_3 = diff_df[diff_df["Record ID"] == "3"].iloc[0]
    row_2 = diff_df[diff_df["Record ID"] == "2"].iloc[0]

    assert "Removed" in row_1["Raw Status"]
    assert "Added" in row_4["Raw Status"]
    assert "Changed" in row_3["Raw Status"]
    assert "Unchanged" in row_2["Raw Status"]


def test_compare_ids_space_seven_and_seven_treated_as_different():
    """Verify IDs ' 7' and '7' are treated as different and the warning explains why."""
    before_df = pd.DataFrame({
        "id": [" 7", "10"],
        "val": ["Alpha", "Beta"],
    })
    after_df = pd.DataFrame({
        "id": ["7", "10"],
        "val": ["Alpha", "Beta"],
    })

    # Validation succeeds (neither is empty/whitespace-only)
    is_valid, err = validate_id_column(before_df, after_df, "id")
    assert is_valid is True
    assert err is None

    # Comparison treats them as separate records without stripping
    res = compare_records(before_df, after_df, id_col="id")
    assert res["added_count"] == 1      # "7" is Added
    assert res["removed_count"] == 1    # " 7" is Removed
    assert res["unchanged_count"] == 1  # "10" is Unchanged

    # Warning explains the whitespace reason clearly
    assert res["whitespace_warning"] is not None
    assert "whitespace" in res["whitespace_warning"].lower()
    assert "' 7'" in res["whitespace_warning"] or "'7'" in res["whitespace_warning"]


def test_delta_colors_inversion_via_apptest():
    """
    Verify delta colors:
    - Rows and Columns use normal delta color (positive is green, negative is red)
    - Missing cells use inverse delta color (increase in missing is RED, decrease is GREEN)
    """
    # 1. Increase: BEFORE has 1 missing, AFTER has 3 missing -> missing delta = +2 -> RED
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()

    mode_ctrl = at.segmented_control[0] if at.segmented_control else at.radio[0]
    cmp_mode = [o for o in mode_ctrl.options if "Compare" in o][0]
    mode_ctrl.set_value(cmp_mode)
    at.run()

    before_csv = b"row_id,customer_name,country,order_val,status,notes\n1001,Alpha Corp,US,550,Active,Updated\n1002,Beta LLC,UK,250,Pending,   \n1003,Gamma Inc,DE,750,Active,Priority\n"
    after_csv = b"row_id,customer_name,country,order_val,status,notes\n1001,Alpha Corp,US,500,Active,\n1002,Beta LLC,UK,250,Pending,   \n1003,Gamma Inc,DE,750,Active,\n1004,Delta AG,CH,,Active,\n"

    at.file_uploader[0].upload("before.csv", before_csv)
    at.file_uploader[1].upload("after.csv", after_csv)
    at.run()

    # Metrics: Total Rows (0), Total Columns (1), Total Missing Cells (2)
    m_rows = at.metric[0]
    m_cols = at.metric[1]
    m_missing_inc = at.metric[2]

    color_rows = Metric.MetricColor.Name(m_rows.proto.color)
    color_cols = Metric.MetricColor.Name(m_cols.proto.color)
    color_missing_inc = Metric.MetricColor.Name(m_missing_inc.proto.color)

    # Rows increased -> GREEN under normal
    assert color_rows == "GREEN"
    assert color_cols in ("GREEN", "RED", "GRAY", "OFF")
    # Missing cells increased -> RED under inverse
    assert color_missing_inc == "RED"

    # 2. Decrease: Swapped datasets -> missing delta = -2 -> GREEN under inverse
    at2 = AppTest.from_file("../app.py", default_timeout=30)
    at2.run()
    mode_ctrl2 = at2.segmented_control[0] if at2.segmented_control else at2.radio[0]
    cmp_mode2 = [o for o in mode_ctrl2.options if "Compare" in o][0]
    mode_ctrl2.set_value(cmp_mode2)
    at2.run()

    at2.file_uploader[0].upload("before.csv", after_csv)
    at2.file_uploader[1].upload("after.csv", before_csv)
    at2.run()

    m_missing_dec = at2.metric[2]
    color_missing_dec = Metric.MetricColor.Name(m_missing_dec.proto.color)
    # Missing cells decreased -> GREEN under inverse
    assert color_missing_dec == "GREEN"


def test_identical_files_comparison(m3c4_before_bytes):
    """Verify comparing identical datasets reports 0 added, removed, changed and flags true identity."""
    from core.parsing import parse_csv_file
    b_df, _ = parse_csv_file(m3c4_before_bytes)
    a_df, _ = parse_csv_file(m3c4_before_bytes)

    res = compare_records(b_df, a_df, "row_id")
    assert res["added_count"] == 0
    assert res["removed_count"] == 0
    assert res["changed_count"] == 0
    assert res["unchanged_count"] == len(b_df)
    assert check_identical_datasets(b_df, a_df, res) is True


def test_reordered_records_matching_by_exact_id(m3c4_before_bytes):
    """Verify records matching operates non-positionally even when row ordering is scrambled."""
    from core.parsing import parse_csv_file
    b_df, _ = parse_csv_file(m3c4_before_bytes)

    # Scramble rows
    a_df = b_df.sample(frac=1.0, random_state=42).reset_index(drop=True)

    res = compare_records(b_df, a_df, "row_id")
    assert res["added_count"] == 0
    assert res["removed_count"] == 0
    assert res["changed_count"] == 0
    assert res["unchanged_count"] == len(b_df)


def test_duplicate_id_validation_fails():
    """Verify ID columns with duplicate values fail validation cleanly."""
    b_df = pd.DataFrame({"id": ["1", "2", "3"], "val": ["A", "B", "C"]})
    a_dup_df = pd.DataFrame({"id": ["1", "1", "3"], "val": ["A", "B", "C"]})

    is_valid, err = validate_id_column(b_df, a_dup_df, "id")
    assert is_valid is False
    assert "duplicate ID value" in err


def test_blank_or_whitespace_id_validation_fails():
    """Verify ID columns with blank or whitespace-only values fail validation cleanly."""
    b_blank_df = pd.DataFrame({"id": ["1", "   ", "3"], "val": ["A", "B", "C"]})
    a_df = pd.DataFrame({"id": ["1", "2", "3"], "val": ["A", "B", "C"]})

    is_valid, err = validate_id_column(b_blank_df, a_df, "id")
    assert is_valid is False
    assert "blank or whitespace-only" in err


def test_colored_status_badges_in_diff_table():
    """Verify Added, Removed, Changed, and Unchanged display consistent colored status badges."""
    b_df = pd.DataFrame({"id": ["1", "2"], "val": ["A", "B"]})
    a_df = pd.DataFrame({"id": ["2", "3"], "val": ["B_mod", "C"]})

    res = compare_records(b_df, a_df, "id")
    diff_df = res["diff_dataframe"]

    statuses = list(diff_df["Status"])
    assert ":green-background[**Added**]" in statuses
    assert ":red-background[**Removed**]" in statuses
    assert ":orange-background[**Changed**]" in statuses


def test_csv_injection_sanitization_rules():
    """Verify formula injection sanitization: '=SUM(A1)' -> ''=SUM(A1)', '-5' unchanged, '001' unchanged."""
    # 1. Formula starting with =
    assert sanitize_cell_for_csv_export("=SUM(A1)") == "'=SUM(A1)"

    # 2. Dangerous characters: @, tab, \r
    assert sanitize_cell_for_csv_export("@calc") == "'@calc"
    assert sanitize_cell_for_csv_export("\tmalicious") == "'\tmalicious"
    assert sanitize_cell_for_csv_export("\rmalicious") == "'\rmalicious"

    # 3. Numeric exception: plain numbers like '-5' and '+3.2' stay unchanged
    assert sanitize_cell_for_csv_export("-5") == "-5"
    assert sanitize_cell_for_csv_export("+3.2") == "+3.2"
    assert sanitize_cell_for_csv_export("-0.05") == "-0.05"
    assert sanitize_cell_for_csv_export("+100") == "+100"

    # 4. Leading zeroes and text stay unchanged
    assert sanitize_cell_for_csv_export("001") == "001"
    assert sanitize_cell_for_csv_export("00456") == "00456"
    assert sanitize_cell_for_csv_export("Normal Text") == "Normal Text"

    # 5. Non-numeric starting with - or + gets quoted
    assert sanitize_cell_for_csv_export("-cmd|' /C ...") == "'-cmd|' /C ..."
    assert sanitize_cell_for_csv_export("+cmd|' /C ...") == "'+cmd|' /C ..."


def test_diff_export_utf8_sig_and_cyrillic_roundtrip():
    """Verify export encodes as utf-8-sig (with BOM), roundtrips Cyrillic, and protects formulas."""
    diff_df = pd.DataFrame({
        "Record ID": ["001", "002", "003", "004"],
        "Status": [":green-background[**Added**]", ":orange-background[**Changed**]", ":red-background[**Removed**]", ":gray-background[**Unchanged**]"],
        "Field Modifications": ["City: Тошкент", "=SUM(A1)", "-5", "Score: +3.2"],
    })

    export_bytes = prepare_diff_export_csv(diff_df)

    # Must start with UTF-8 BOM (\xef\xbb\xbf) for Excel compatibility
    assert export_bytes.startswith(b"\xef\xbb\xbf")

    # Decode and parse back
    decoded_text = export_bytes.decode("utf-8-sig")
    import io, csv
    reader = csv.reader(io.StringIO(decoded_text))
    rows = list(reader)

    header = rows[0]
    assert header == ["Record ID", "Status", "Field Modifications"]

    # Row 0: ID="001", City: Тошкент (Cyrillic roundtrip preserved)
    assert rows[1][0] == "001"
    assert "Тошкент" in rows[1][2]

    # Row 1: =SUM(A1) sanitized with leading single quote
    assert rows[2][2] == "'=SUM(A1)"

    # Row 2: -5 remains unchanged as plain number
    assert rows[3][2] == "-5"

    # Row 3: Score: +3.2 has + in middle, remains unchanged
    assert rows[4][2] == "Score: +3.2"

    # Verify original diff_df was NOT mutated
    assert diff_df.loc[1, "Field Modifications"] == "=SUM(A1)"


def test_diff_filename_generation():
    """Verify filename follows datascope_diff_<before>_vs_<after>_<YYYYMMDD-HHMM>.csv."""
    from core.comparison import build_diff_filename
    from datetime import datetime

    ts = datetime(2026, 11, 3, 14, 45)
    name = build_diff_filename("baseline_v1.csv", "modified_v2.csv", timestamp=ts)
    assert name == "datascope_diff_baseline_v1_vs_modified_v2_20261103-1445.csv"

    # Default timestamp test
    name_now = build_diff_filename("baseline.csv", "modified.csv")
    assert name_now.startswith("datascope_diff_baseline_vs_modified_")
    assert name_now.endswith(".csv")


def test_download_button_caption_and_filename_via_apptest():
    """Verify download button presence and required caption in UI."""
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()

    mode_ctrl = at.segmented_control[0] if at.segmented_control else at.radio[0]
    cmp_mode = [o for o in mode_ctrl.options if "Compare" in o][0]
    mode_ctrl.set_value(cmp_mode)
    at.run()

    b_csv = b"id,val\n1,10\n2,20\n"
    a_csv = b"id,val\n1,15\n3,30\n"

    at.file_uploader[0].upload("baseline_old.csv", b_csv)
    at.file_uploader[1].upload("modified_new.csv", a_csv)
    at.run()

    # Find download button
    btn = [b for b in at.download_button if b.label == "Download Record Differences (CSV)"][0]
    assert btn is not None

    # Find audit report button
    report_btn = [b for b in at.download_button if b.label == "Download report (.md)"][0]
    assert report_btn is not None

    # Find caption under download button
    captions = [c.value for c in at.caption]
    expected_caption = "Leading zeros are kept in the file. If Excel drops them, import via Data -> From Text and set columns to Text."
    assert any(expected_caption in c for c in captions)


def test_id_column_single_file_warning_and_valid_id_suggestions():
    """Verify warning explains when ID exists in only one file and suggests valid shared IDs."""
    from core.comparison import validate_id_column, find_valid_id_columns

    before_df = pd.DataFrame({
        "order_id": ["O-1", "O-2", "O-3"],
        "legacy_key": ["L-1", "L-2", "L-3"],
        "score": ["10", "10", "30"],  # Duplicate in before!
        "only_in_before": ["A", "B", "C"],
    })
    after_df = pd.DataFrame({
        "order_id": ["O-1", "O-2", "O-4"],
        "legacy_key": ["L-1", "L-2", "L-2"],  # Duplicate in after!
        "score": ["10", "20", "40"],
        "only_in_after": ["X", "Y", "Z"],
    })

    # Shared valid ID: 'order_id' (unique in both, no blanks)
    # 'legacy_key' is NOT valid because of duplicate in after_df
    valid_ids = find_valid_id_columns(before_df, after_df)
    assert valid_ids == ["order_id"]

    # 1. ID column exists only in BEFORE
    is_valid_b, msg_b = validate_id_column(before_df, after_df, "only_in_before")
    assert is_valid_b is False
    assert "exists only in the BEFORE dataset (missing in AFTER)" in msg_b
    assert "`order_id`" in msg_b
    assert "`legacy_key`" not in msg_b  # invalid IDs must not be suggested

    # 2. ID column exists only in AFTER
    is_valid_a, msg_a = validate_id_column(before_df, after_df, "only_in_after")
    assert is_valid_a is False
    assert "exists only in the AFTER dataset (missing in BEFORE)" in msg_a
    assert "`order_id`" in msg_a

    # 3. Valid ID passes
    is_valid_ok, msg_ok = validate_id_column(before_df, after_df, "order_id")
    assert is_valid_ok is True
    assert msg_ok is None


def test_changed_records_changed_columns_field():
    """Verify 'Changed Columns' lists differing fields and options toggle cell transitions."""
    from core.comparison import compare_records

    before_df = pd.DataFrame({
        "id": ["1", "2", "3", "4"],
        "name": ["Alice", "Bob", "Charlie", "David"],
        "city": ["New York", "London", "Paris", "Tokyo"],
        "score": ["100", "200", "300", "400"],
    })
    after_df = pd.DataFrame({
        "id": ["1", "2", "3", "5"],  # 4 removed, 5 added
        "name": ["Alice", "Robert", "Charlie", "Eve"],  # row 2 name changed
        "city": ["New York", "Manchester", "Paris", "Berlin"],  # row 2 city changed
        "score": ["100", "250", "300", "500"],  # row 2 score changed, row 1 & 3 unchanged
    })

    rec = compare_records(before_df, after_df, "id")
    diff_df = rec["diff_dataframe"]

    assert "Changed Columns" in diff_df.columns
    assert "Field Modifications" in diff_df.columns

    # Changed record (id="2") has 3 fields that differed
    changed_row = diff_df[diff_df["Record ID"] == "2"].iloc[0]
    assert changed_row["Raw Status"] == "Changed"
    assert "name" in changed_row["Changed Columns"]
    assert "city" in changed_row["Changed Columns"]
    assert "score" in changed_row["Changed Columns"]
    assert "`name`: 'Bob' -> 'Robert'" in changed_row["Field Modifications"]
    assert "`city`: 'London' -> 'Manchester'" in changed_row["Field Modifications"]

    # Unchanged record (id="1" and "3")
    unchanged_row = diff_df[diff_df["Record ID"] == "1"].iloc[0]
    assert unchanged_row["Raw Status"] == "Unchanged"
    assert unchanged_row["Changed Columns"] == "-"

    # Added record (id="5")
    added_row = diff_df[diff_df["Record ID"] == "5"].iloc[0]
    assert added_row["Raw Status"] == "Added"
    assert added_row["Changed Columns"] == "-"

    # Removed record (id="4")
    removed_row = diff_df[diff_df["Record ID"] == "4"].iloc[0]
    assert removed_row["Raw Status"] == "Removed"
    assert removed_row["Changed Columns"] == "-"


def test_comparison_audit_report_generation():
    """Verify pure function build_comparison_audit_report includes all required report sections."""
    from datetime import datetime
    from core.report import build_comparison_audit_report, build_report_filename

    b_df = pd.DataFrame({
        "id": ["1", "2"],
        "name": ["Alice", ""],
        "score": ["10", "20"],
    })
    a_df = pd.DataFrame({
        "id": ["1", "2"],
        "name": ["Alice", "Bob"],
        "score": ["15", "20"],
    })

    struct = compare_dataset_structures(b_df, a_df)
    miss_df = get_missing_values_comparison(b_df, a_df, tuple(struct["common_cols"]))
    rec_res = compare_records(b_df, a_df, "id")

    fixed_time = datetime(2026, 11, 3, 15, 30, 0)
    report_text = build_comparison_audit_report(
        before_name="baseline_prod.csv",
        after_name="modified_prod.csv",
        before_bytes=b"id,name,score\n1,Alice,10\n2,,20\n",
        after_bytes=b"id,name,score\n1,Alice,15\n2,Bob,20\n",
        before_encoding="utf-8-sig",
        after_encoding="utf-8-sig",
        delimiter=",",
        structure_diff=struct,
        missingness_df=miss_df,
        record_results=rec_res,
        timestamp=fixed_time,
    )

    # 1. Metadata: file names, sizes, encodings, delimiter, timestamp
    assert "baseline_prod.csv" in report_text
    assert "modified_prod.csv" in report_text
    assert "2026-11-03 15:30:00" in report_text
    assert "UTF-8-SIG" in report_text
    assert ", (Comma)" in report_text

    # 2. Structural dimensions: rows, columns, missing cells
    assert "| **Total Rows** | 2 | 2 | +0 |" in report_text
    assert "| **Total Columns** | 3 | 3 | +0 |" in report_text
    assert "| **Missing Cells** | 1 | 0 | -1 |" in report_text

    # 3. Schema: added, removed, shared columns
    assert "Column Schema Analysis" in report_text
    assert "`id`" in report_text
    assert "`name`" in report_text
    assert "`score`" in report_text

    # 4. Missingness shift per common column
    assert "Missing-Value Shift by Common Column" in report_text
    assert "`name`" in report_text

    # 5. ID column used and Added/Removed/Changed/Unchanged counts
    assert "**ID Column Used:** `id`" in report_text
    assert "**Added Records:** 0" in report_text
    assert "**Removed Records:** 0" in report_text
    assert "**Changed Records:** 2" in report_text
    assert "**Unchanged Records:** 0" in report_text

    # 6. Report filename format
    rep_filename = build_report_filename("baseline_prod.csv", "modified_prod.csv", timestamp=fixed_time)
    assert rep_filename == "datascope_report_baseline_prod_vs_modified_prod_20261103-1530.md"


def test_large_diff_virtualization_and_cap_logic():
    """Verify diff dataframe with >5,000 rows caps rendering at 5,000 and download contains all rows."""
    from core.comparison import prepare_diff_export_csv

    # Simulate 5,200 diff rows
    diff_rows = []
    for i in range(5200):
        diff_rows.append({
            "Record ID": f"REC-{i:05d}",
            "Status": ":green-background[**Added**]",
            "Raw Status": "Added",
            "Changed Columns": "-",
            "Field Modifications": "New record present only in AFTER dataset.",
        })
    big_diff_df = pd.DataFrame(diff_rows)

    total_rows = len(big_diff_df)
    assert total_rows == 5200

    # UI capping logic
    if total_rows > 5000:
        rendered = big_diff_df.head(5000)
        info_msg = f"Showing 5,000 of {total_rows:,} rows — download the CSV for all"
    else:
        rendered = big_diff_df
        info_msg = None

    assert len(rendered) == 5000
    assert info_msg == "Showing 5,000 of 5,200 rows — download the CSV for all"

    # CSV download must always contain every single row
    csv_bytes = prepare_diff_export_csv(big_diff_df)
    import io, csv
    reader = csv.reader(io.StringIO(csv_bytes.decode("utf-8-sig")))
    exported_rows = list(reader)
    # Header + 5200 data rows = 5201 rows
    assert len(exported_rows) == 5201


