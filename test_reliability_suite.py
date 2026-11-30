import sys
import os
import io
import pandas as pd
from streamlit.testing.v1 import AppTest
from streamlit.proto.Metric_pb2 import Metric

sys.stdout.reconfigure(encoding='utf-8')

def run_tests():
    print("=" * 80)
    print("DATA-SCOPE COMPREHENSIVE RELIABILITY TEST SUITE")
    print("=" * 80)
    
    with open("M3C4_BEFORE.csv", "rb") as f:
        before_bytes = f.read()
    with open("M3C4_AFTER.csv", "rb") as f:
        after_bytes = f.read()
    with open("M3C4_REORDERED_BEFORE.csv", "rb") as f:
        reordered_bytes = f.read()
    with open("M3C4_DUPLICATE_ID.csv", "rb") as f:
        dup_id_bytes = f.read()
    with open("M3C4_TEXT_IDS.csv", "rb") as f:
        text_id_bytes = f.read()

    results = []

    # --------------------------------------------------------------------------
    # TEST 1: Identical Files Comparison
    # --------------------------------------------------------------------------
    print("\n[TEST 1] Identical Files Comparison (M3C4_BEFORE.csv vs M3C4_BEFORE.csv)")
    try:
        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_BEFORE.csv", before_bytes)
        at.file_uploader[1].upload("M3C4_BEFORE.csv", before_bytes)
        at.run()

        metrics = {m.label: (m.value, m.delta, Metric.MetricColor.Name(m.proto.color)) for m in at.metric}
        row_val, row_delta, row_color = metrics.get("Total Rows", ("", "", ""))
        col_val, col_delta, col_color = metrics.get("Total Columns", ("", "", ""))
        miss_val, miss_delta, miss_color = metrics.get("Total Missing Cells", ("", "", ""))
        add_rec = metrics.get("Added Records", ("", "", ""))[0]
        rem_rec = metrics.get("Removed Records", ("", "", ""))[0]
        chg_rec = metrics.get("Changed Records", ("", "", ""))[0]
        unchg_rec = metrics.get("Unchanged Records", ("", "", ""))[0]

        success_msgs = [s.value for s in at.success]
        no_changes_found = any("No Changes" in s for s in success_msgs)

        actual_output = (
            f"Rows: {row_val} (delta: {row_delta}, color: {row_color}), "
            f"Cols: {col_val} (delta: {col_delta}, color: {col_color}), "
            f"Missing: {miss_val} (delta: {miss_delta}, color: {miss_color}), "
            f"Records [Added: {add_rec}, Removed: {rem_rec}, Changed: {chg_rec}, Unchanged: {unchg_rec}], "
            f"No-Changes banner: {'Present' if no_changes_found else 'Missing'}"
        )
        print("Actual Output:", actual_output)

        assert row_delta == "0" and row_color == "GRAY"
        assert col_delta == "0" and col_color == "GRAY"
        assert miss_delta == "0" and miss_color == "GRAY"
        assert add_rec == "0" and rem_rec == "0" and chg_rec == "0" and unchg_rec == "6"
        assert no_changes_found
        print("Status: PASS")
        results.append(("Identical Files Comparison", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Identical Files Comparison", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 2: Reordered Records Matching
    # --------------------------------------------------------------------------
    print("\n[TEST 2] Reordered Records (M3C4_BEFORE.csv vs M3C4_REORDERED_BEFORE.csv)")
    try:
        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_BEFORE.csv", before_bytes)
        at.file_uploader[1].upload("M3C4_REORDERED_BEFORE.csv", reordered_bytes)
        at.run()

        metrics = {m.label: (m.value, m.delta) for m in at.metric}
        add_rec = metrics.get("Added Records", ("", ""))[0]
        rem_rec = metrics.get("Removed Records", ("", ""))[0]
        chg_rec = metrics.get("Changed Records", ("", ""))[0]
        unchg_rec = metrics.get("Unchanged Records", ("", ""))[0]
        success_msgs = [s.value for s in at.success]
        no_changes_found = any("No Changes" in s for s in success_msgs)

        actual_output = (
            f"Exact text ID matching (disregarding row order): "
            f"Added: {add_rec}, Removed: {rem_rec}, Changed: {chg_rec}, Unchanged: {unchg_rec}. "
            f"No-Changes banner: {'Present' if no_changes_found else 'Missing'}"
        )
        print("Actual Output:", actual_output)

        assert add_rec == "0" and rem_rec == "0" and chg_rec == "0" and unchg_rec == "6"
        assert no_changes_found
        print("Status: PASS")
        results.append(("Reordered Records Matching", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Reordered Records Matching", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 3: Duplicate IDs Handling
    # --------------------------------------------------------------------------
    print("\n[TEST 3] Duplicate IDs Validation (M3C4_BEFORE.csv vs M3C4_DUPLICATE_ID.csv)")
    try:
        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_BEFORE.csv", before_bytes)
        at.file_uploader[1].upload("M3C4_DUPLICATE_ID.csv", dup_id_bytes)
        at.run()

        metrics = {m.label: (m.value, m.delta) for m in at.metric}
        row_val, row_delta = metrics.get("Total Rows", ("", ""))
        col_val, col_delta = metrics.get("Total Columns", ("", ""))
        miss_val, miss_delta = metrics.get("Total Missing Cells", ("", ""))

        warnings = [w.value for w in at.warning]
        dup_warning = [w for w in warnings if "duplicate ID" in w]

        actual_output = (
            f"Summary Dashboard: Rows={row_val} (delta {row_delta}), Cols={col_val} (delta {col_delta}), Missing={miss_val} (delta {miss_delta}). "
            f"Record Matching Warning: {dup_warning[0].splitlines()[0] if dup_warning else 'None'}"
        )
        print("Actual Output:", actual_output)

        assert row_val == "7" and row_delta == "1"
        assert col_val == "6" and col_delta == "0"
        assert miss_val == "1" and miss_delta == "-2"
        assert len(dup_warning) > 0 and "duplicate ID value(s) in AFTER dataset" in dup_warning[0]
        assert "Added Records" not in metrics
        print("Status: PASS")
        results.append(("Duplicate IDs Handling", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Duplicate IDs Handling", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 4: Leading-Zero IDs & Literal NA/null Values
    # --------------------------------------------------------------------------
    print("\n[TEST 4] Leading-Zero IDs & Literal NA/null Values (M3C4_TEXT_IDS.csv)")
    try:
        text_id_modified = b"row_id,label,value\n001,NA,10\n1,null,5\n"

        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_TEXT_IDS.csv", text_id_bytes)
        at.file_uploader[1].upload("M3C4_TEXT_IDS_MODIFIED.csv", text_id_modified)
        at.run()

        metrics = {m.label: (m.value, m.delta) for m in at.metric}
        miss_val, miss_delta = metrics.get("Total Missing Cells", ("", ""))
        add_rec = metrics.get("Added Records", ("", ""))[0]
        rem_rec = metrics.get("Removed Records", ("", ""))[0]
        chg_rec = metrics.get("Changed Records", ("", ""))[0]
        unchg_rec = metrics.get("Unchanged Records", ("", ""))[0]

        rec_df = at.dataframe[1].value
        record_ids = list(rec_df["Record ID"])
        statuses = list(rec_df["Status"])

        actual_output = (
            f"Missing Cells: {miss_val} (delta {miss_delta}) -> strings 'NA', 'null' and numeric 0 counted as valid cells. "
            f"Matched IDs: {record_ids} (ID '001' preserved with leading zero, separate from '1'). "
            f"Records [Added: {add_rec}, Removed: {rem_rec}, Changed: {chg_rec}, Unchanged: {unchg_rec}]. "
            f"Badges: {statuses}"
        )
        print("Actual Output:", actual_output)

        assert miss_val == "0" and miss_delta == "0"
        assert record_ids == ["001", "1"]
        assert chg_rec == "1" and unchg_rec == "1"
        print("Status: PASS")
        results.append(("Leading-zero IDs & Literal NA/null values", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Leading-zero IDs & Literal NA/null values", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 5: Invalid IDs (Blank/Whitespace IDs)
    # --------------------------------------------------------------------------
    print("\n[TEST 5] Invalid IDs (Blank/Whitespace IDs)")
    try:
        blank_id_csv = b"row_id,name,score\nA,Amina,70\n  ,Bek,85\nC,Chen,90\n"
        valid_id_csv = b"row_id,name,score\nA,Amina,70\nB,Bek,85\nC,Chen,90\n"

        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("valid_id.csv", valid_id_csv)
        at.file_uploader[1].upload("blank_id.csv", blank_id_csv)
        at.run()

        metrics = {m.label: (m.value, m.delta) for m in at.metric}
        warnings = [w.value for w in at.warning]
        blank_warning = [w for w in warnings if "blank or whitespace-only" in w]

        actual_output = (
            f"Summary active: Rows={metrics.get('Total Rows', ('', ''))[0]}, "
            f"Cols={metrics.get('Total Columns', ('', ''))[0]}. "
            f"Warning for invalid ID: {blank_warning[0].splitlines()[0] if blank_warning else 'None'}"
        )
        print("Actual Output:", actual_output)

        assert len(blank_warning) > 0 and "blank or whitespace-only value(s) in AFTER dataset" in blank_warning[0]
        assert "Added Records" not in metrics
        print("Status: PASS")
        results.append(("Invalid IDs (Blanks/Whitespace)", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Invalid IDs (Blanks/Whitespace)", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 6: Missing-Cell Delta Colors (Inverse Delta Color)
    # --------------------------------------------------------------------------
    print("\n[TEST 6] Missing-Cell Delta Colors (Inverse Delta Color Verification)")
    try:
        # Increase: BEFORE has 1 missing, AFTER has 3 missing -> delta = +2 -> RED
        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_AFTER.csv", after_bytes)
        at.file_uploader[1].upload("M3C4_BEFORE.csv", before_bytes)
        at.run()

        m_inc = at.metric[2]
        color_inc = Metric.MetricColor.Name(m_inc.proto.color)

        # Decrease: BEFORE has 3 missing, AFTER has 1 missing -> delta = -2 -> GREEN
        at2 = AppTest.from_file("app.py", default_timeout=20)
        at2.run()
        cmp_mode2 = [o for o in at2.radio[0].options if "Compare Datasets" in o][0]
        at2.radio[0].set_value(cmp_mode2)
        at2.run()
        at2.file_uploader[0].upload("M3C4_BEFORE.csv", before_bytes)
        at2.file_uploader[1].upload("M3C4_AFTER.csv", after_bytes)
        at2.run()

        m_dec = at2.metric[2]
        color_dec = Metric.MetricColor.Name(m_dec.proto.color)

        actual_output = (
            f"Missing Increase (+2 missing): delta={m_inc.delta}, color={color_inc} (RED, not green). "
            f"Missing Decrease (-2 missing): delta={m_dec.delta}, color={color_dec} (GREEN)."
        )
        print("Actual Output:", actual_output)

        assert color_inc == "RED", f"Expected RED on increase, got {color_inc}"
        assert color_dec == "GREEN", f"Expected GREEN on decrease, got {color_dec}"
        print("Status: PASS")
        results.append(("Missing-Cell Delta Colors", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Missing-Cell Delta Colors", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 7: Consistent Colored Status Badges in Record Comparison Table
    # --------------------------------------------------------------------------
    print("\n[TEST 7] Colored Status Badges in Record Comparison Table")
    try:
        at = AppTest.from_file("app.py", default_timeout=20)
        at.run()
        cmp_mode = [o for o in at.radio[0].options if "Compare Datasets" in o][0]
        at.radio[0].set_value(cmp_mode)
        at.run()
        at.file_uploader[0].upload("M3C4_BEFORE.csv", before_bytes)
        at.file_uploader[1].upload("M3C4_AFTER.csv", after_bytes)
        at.run()

        rec_df = at.dataframe[1].value
        statuses = set(rec_df["Status"])
        expected_statuses = {
            ":green-background[**Added**]",
            ":red-background[**Removed**]",
            ":orange-background[**Changed**]"
        }
        actual_output = f"Status Badges in dataframe: {sorted(list(statuses))}"
        print("Actual Output:", actual_output)

        assert expected_statuses.issubset(statuses)
        print("Status: PASS")
        results.append(("Colored Status Badges", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Colored Status Badges", "FAIL", str(e)))

    # --------------------------------------------------------------------------
    # TEST 8: Floating Stickers and Decorative Animations Removed
    # --------------------------------------------------------------------------
    print("\n[TEST 8] Floating Stickers and Decorative Animations Removal Verification")
    try:
        with open("app.py", "r", encoding="utf-8") as f:
            code = f.read()

        has_stickers_html = "floating-stickers-container" in code
        has_drift_keyframes = "driftUp" in code
        has_sticker_class = ".floating-sticker" in code

        actual_output = (
            f"floating-stickers-container in app.py: {has_stickers_html}, "
            f"driftUp keyframes in app.py: {has_drift_keyframes}, "
            f"floating-sticker CSS in app.py: {has_sticker_class}"
        )
        print("Actual Output:", actual_output)

        assert not has_stickers_html
        assert not has_drift_keyframes
        assert not has_sticker_class
        print("Status: PASS")
        results.append(("Floating Stickers & Animations Removal", "PASS", actual_output))
    except Exception as e:
        print("Status: FAIL -", str(e))
        results.append(("Floating Stickers & Animations Removal", "FAIL", str(e)))

    print("\n" + "=" * 80)
    print("FINAL TEST SUMMARY")
    print("=" * 80)
    all_passed = True
    for name, status, out in results:
        print(f"[{status}] {name}")
        if status != "PASS":
            all_passed = False
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
