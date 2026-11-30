"""
Data-Scope Edge Cases & Data Integrity Test Suite
Verifies Zero Mutation Guarantee, 5MB upload boundary, leading-zero preservation,
and strict missing-value taxonomy under adverse conditions.
"""

import sys
import io
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")

from core.parsing import parse_csv_file, count_missing_cells, is_missing_cell, MAX_FILE_SIZE_BYTES
from core.profiling import get_dataset_overview_metrics, get_space_only_rows, get_duplicate_rows
from core.comparison import compare_records, validate_id_column


def test_edge_cases():
    print("=" * 80)
    print("TESTING DATA INTEGRITY & EDGE CASES")
    print("=" * 80)

    # 1. Zero Mutation Guarantee Verification
    raw_content = "id,name,value\n001,  alpha  ,100\n002,beta,200\n"
    df, err = parse_csv_file(raw_content.encode("utf-8"))
    assert err is None
    assert df.loc[0, "name"] == "  alpha  ", "Leading and trailing spaces must not be stripped"
    assert df.loc[0, "id"] == "001", "Leading zero must not be stripped"
    print("[PASS] Zero Mutation: Raw spaces and leading zeros preserved exactly.")

    # 2. Strict Missing Value Taxonomy
    test_csv = "colA,colB,colC\n,   ,0\nNA,null,\t\n"
    df_missing, err = parse_csv_file(test_csv.encode("utf-8"))
    assert err is None

    # colA: row 0 is empty (missing), row 1 is 'NA' (valid)
    assert is_missing_cell(df_missing.loc[0, "colA"]) is True
    assert is_missing_cell(df_missing.loc[1, "colA"]) is False, "'NA' must be treated as valid"

    # colB: row 0 is '   ' (space-only, missing), row 1 is 'null' (valid)
    assert is_missing_cell(df_missing.loc[0, "colB"]) is True
    assert is_missing_cell(df_missing.loc[1, "colB"]) is False, "'null' must be treated as valid"

    # colC: row 0 is '0' (valid), row 1 is '\t' (space-only, missing)
    assert is_missing_cell(df_missing.loc[0, "colC"]) is False, "'0' must be treated as valid"
    assert is_missing_cell(df_missing.loc[1, "colC"]) is True, "Tab character must be treated as missing"

    missing_info = count_missing_cells(df_missing)
    assert missing_info["empty_nan"] == 1, "Only 1 ordinary empty cell"
    assert missing_info["space_only"] == 2, "2 whitespace cells ('   ' and '\t')"
    assert missing_info["total_missing"] == 3
    print("[PASS] Missing-Value Taxonomy: Distinguishes empty vs space-only vs valid ('0', 'NA', 'null').")

    # 3. 5 MB File Size Guard Enforcement
    oversized_bytes = b"col1,col2\n" + (b"val1,val2\n" * 600000)  # ~6 MB
    assert len(oversized_bytes) > MAX_FILE_SIZE_BYTES
    df_over, err_over = parse_csv_file(oversized_bytes)
    assert df_over is None
    assert "exceeds the 5 MB limit" in err_over
    print("[PASS] 5 MB Boundary Guard: Files > 5 MB rejected cleanly before parsing.")

    # 4. Duplicate Rows and Space-Only Filtering
    dup_csv = "id,status\n1,active\n2,inactive\n1,active\n3,  \n"
    df_dup, _ = parse_csv_file(dup_csv.encode("utf-8"))
    dup_rows = get_duplicate_rows(df_dup)
    assert len(dup_rows) == 2, "Should identify the 2 duplicate rows"

    space_rows = get_space_only_rows(df_dup)
    assert len(space_rows) == 1, "Should identify row 3 with space-only cell"
    assert space_rows.iloc[0]["id"] == "3"
    print("[PASS] Row Filters: Duplicate rows and space-only rows filtered accurately.")

    # 5. Identifier Validation Rules
    valid_df = pd.DataFrame({"id": ["A1", "A2", "A3"], "val": ["1", "2", "3"]})
    blank_id_df = pd.DataFrame({"id": ["A1", "  ", "A3"], "val": ["1", "2", "3"]})
    dup_id_df = pd.DataFrame({"id": ["A1", "A1", "A3"], "val": ["1", "2", "3"]})

    ok, msg = validate_id_column(valid_df, blank_id_df, "id")
    assert not ok and "blank or whitespace-only" in msg

    ok, msg = validate_id_column(valid_df, dup_id_df, "id")
    assert not ok and "duplicate ID" in msg

    ok, msg = validate_id_column(valid_df, valid_df, "id")
    assert ok and msg is None
    print("[PASS] Identifier Validation: Blanks, whitespace-only, and duplicates rejected.")

    # 6. BOM Handling (UTF-8-SIG First)
    bom_csv = b"\xef\xbb\xbfID,name\n1,Alice\n"
    df_bom, err_bom, enc_bom = parse_csv_file(bom_csv)
    assert err_bom is None and enc_bom == "utf-8-sig"
    assert df_bom.columns[0] == "ID", "Header from BOM file must equal exactly 'ID'"
    print("[PASS] BOM Handling: Header 'ID' matches exactly without '\\ufeff'.")

    # 7. CP1251 Cyrillic Roundtrip
    cp1251_bytes = "city,country\nТошкент,Узбекистан\n".encode("cp1251")
    df_cyr, err_cyr, enc_cyr = parse_csv_file(cp1251_bytes)
    assert err_cyr is None and enc_cyr == "cp1251"
    assert df_cyr.loc[0, "city"] == "Тошкент", "Cyrillic value must roundtrip exactly"
    print("[PASS] CP1251 Cyrillic: Decoded properly with 'Тошкент' preserved.")

    # 8. Duplicate Headers Guard
    df_dup_h, err_dup_h = parse_csv_file(b"a,a,b\n1,2,3\n")
    assert df_dup_h is None and "duplicate" in err_dup_h.lower() and "'a'" in err_dup_h
    print("[PASS] Duplicate Header Guard: 'a,a,b' rejected cleanly naming duplicate column.")

    # 9. Blank Headers Guard
    df_blank_h, err_blank_h = parse_csv_file(b"a,,b\n1,2,3\n")
    assert df_blank_h is None and "blank" in err_blank_h.lower() and "column 2" in err_blank_h.lower()
    print("[PASS] Blank Header Guard: 'a,,b' rejected cleanly naming blank column position.")

    print("\nALL EDGE CASE & INTEGRITY TESTS PASSED!")
    return True


if __name__ == "__main__":
    success = test_edge_cases()
    sys.exit(0 if success else 1)
