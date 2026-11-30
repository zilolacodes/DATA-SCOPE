"""
Tests for core/parsing.py
Covers BOM handling, multi-encoding detection, header validations,
exact 5 MB boundaries, empty/header-only files, ragged rows, and zero-mutation guarantees.
"""

from core.parsing import (
    parse_csv_file,
    is_missing_cell,
    MAX_FILE_SIZE_BYTES,
)


def test_bom_handling_first_column_exact_id():
    """Verify Excel 'CSV UTF-8' with BOM decodes with UTF-8-SIG so header equals 'ID'."""
    excel_csv_bytes = b"\xef\xbb\xbfID,name,score\n101,Alice,98\n102,Bob,85\n"
    res = parse_csv_file(excel_csv_bytes, delimiter=",", filename="excel_bom.csv")

    assert res.error is None
    assert res.df is not None
    assert res.encoding == "utf-8-sig"
    first_col = res.df.columns[0]
    assert first_col == "ID"
    assert not first_col.startswith("\ufeff")
    assert len(first_col) == 2


def test_cp1251_cyrillic_roundtrip():
    """Verify Windows-1251 files containing Cyrillic ('Тошкент') round-trip accurately."""
    cyrillic_text = "city,country,population\nТошкент,Узбекистан,3000000\nМосква,Россия,13000000\n"
    cp1251_bytes = cyrillic_text.encode("cp1251")

    res = parse_csv_file(cp1251_bytes, delimiter=",", filename="cyrillic.csv")

    assert res.error is None
    assert res.df is not None
    assert res.encoding == "cp1251"
    assert res.df.loc[0, "city"] == "Тошкент"
    assert res.df.loc[0, "country"] == "Узбекистан"
    assert res.df.loc[1, "city"] == "Москва"


def test_duplicate_headers_error():
    """Verify header 'a,a,b' produces a descriptive error rather than renaming to 'a.1'."""
    dup_header_bytes = b"a,a,b\n1,2,3\n4,5,6\n"
    res = parse_csv_file(dup_header_bytes, delimiter=",", filename="dup_headers.csv")

    assert res.df is None
    assert res.error is not None
    assert "duplicate" in res.error.lower()
    assert "'a'" in res.error


def test_blank_headers_error_naming_column():
    """Verify header 'a,,b' produces a descriptive error naming the blank column."""
    blank_header_bytes = b"a,,b\n1,2,3\n4,5,6\n"
    res = parse_csv_file(blank_header_bytes, delimiter=",", filename="blank_headers.csv")

    assert res.df is None
    assert res.error is not None
    assert "blank" in res.error.lower()
    assert "column 2" in res.error.lower()


def test_file_limit_is_200_mb():
    """The shipped limit; the boundary tests below exercise the check at a small size."""
    assert MAX_FILE_SIZE_BYTES == 200 * 1024 * 1024


def test_boundary_exact_5mb_accepted(exactly_5mb_csv_bytes, monkeypatch):
    import core.parsing
    monkeypatch.setattr(core.parsing, "MAX_FILE_SIZE_BYTES", 5_242_880)
    """Verify that a file of exactly 5,242,880 bytes is accepted."""
    assert len(exactly_5mb_csv_bytes) == 5_242_880

    res = parse_csv_file(exactly_5mb_csv_bytes, delimiter=",", filename="exact_5mb.csv")
    assert res.error is None
    assert res.df is not None
    assert len(res.df) > 0


def test_boundary_oversized_5mb_rejected(oversized_5mb_csv_bytes, monkeypatch):
    import core.parsing
    monkeypatch.setattr(core.parsing, "MAX_FILE_SIZE_BYTES", 5_242_880)
    """Verify that a file of 5,242,881 bytes (limit + 1) is cleanly rejected."""
    assert len(oversized_5mb_csv_bytes) == 5_242_881

    res = parse_csv_file(oversized_5mb_csv_bytes, delimiter=",", filename="oversized.csv")
    assert res.df is None
    assert res.error is not None
    assert "the limit is 5 MB" in res.error


def test_empty_file_zero_bytes_friendly_message():
    """Verify that a 0-byte uploaded file returns a friendly error message without crashing."""
    res = parse_csv_file(b"", delimiter=",", filename="empty.csv")
    assert res.df is None
    assert res.error is not None
    assert "empty" in res.error.lower()
    assert "0 bytes" in res.error.lower()


def test_header_only_file_friendly_message_no_crash():
    """Verify that a header-only file parses without crash and yields an empty DataFrame."""
    header_only_bytes = b"id,name,value\n"
    res = parse_csv_file(header_only_bytes, delimiter=",", filename="header_only.csv")
    assert res.error is None
    assert res.df is not None
    assert len(res.df) == 0
    assert list(res.df.columns) == ["id", "name", "value"]


def test_ragged_rows_friendly_error():
    """Verify ragged rows (more fields than headers) raise a friendly error."""
    ragged_bytes = b"colA,colB\nval1,val2,val3_extra\nval4,val5\n"
    res = parse_csv_file(ragged_bytes, delimiter=",", filename="ragged.csv")
    assert res.df is None
    assert res.error is not None
    assert "ragged" in res.error.lower()
    assert "expected 2" in res.error.lower() or "line 2" in res.error.lower()


def test_strict_zero_mutation_preserved():
    """Verify '001', 'NA', 'null', '   ' are preserved exactly without string coercion."""
    csv_bytes = b"code,status,val,spaces\n001,NA,null,   \n002,active,0,  abc  \n"
    res = parse_csv_file(csv_bytes, delimiter=",", filename="zero_mutation.csv")

    assert res.error is None
    assert res.df is not None
    df = res.df

    # Leading zeros
    assert df.loc[0, "code"] == "001"
    assert df.loc[1, "code"] == "002"

    # Literal strings
    assert df.loc[0, "status"] == "NA"
    assert df.loc[0, "val"] == "null"
    assert df.loc[1, "val"] == "0"

    # Preserved spaces
    assert df.loc[0, "spaces"] == "   "
    assert df.loc[1, "spaces"] == "  abc  "

    # Missing taxonomy classification
    assert is_missing_cell(df.loc[0, "spaces"]) is True
    assert is_missing_cell(df.loc[0, "status"]) is False  # 'NA' is valid
    assert is_missing_cell(df.loc[0, "val"]) is False     # 'null' is valid
    assert is_missing_cell(df.loc[1, "val"]) is False     # '0' is valid


def test_unpacking_backwards_compatibility():
    """Verify ParseResult supports both 2-element and 3-element unpacking."""
    csv_bytes = b"id,val\n1,10\n"

    # 3-element unpack
    df3, err3, enc3 = parse_csv_file(csv_bytes)
    assert df3 is not None
    assert err3 is None
    assert enc3 == "utf-8-sig"

    # 2-element unpack
    df2, err2 = parse_csv_file(csv_bytes)
    assert df2 is not None
    assert err2 is None


# --- Fast path: pandas reads once; the Python scan only words the error ---------
import pytest as _pytest
import pandas as pd


@_pytest.mark.parametrize("raw, line", [
    (b"a,b\n1,2,3\n4,5\n", 2),                       # one ragged row
    (b"a,b\n1,2,3\n4,5,6\n", 2),                     # every row +1: pandas would silently use an index
    (b"a,b\n1,2,\n3,4,\n", 2),                       # trailing delimiter on every row
    (b"a,b\n" + b"1,2\n" * 1000 + b"x,y,z\n", 1002),  # ragged far down the file
])
def test_ragged_rows_still_reported_with_line_number(raw, line):
    res = parse_csv_file(raw, delimiter=",", filename="r.csv")
    assert res.df is None
    assert f"line {line}:" in res.error


@_pytest.mark.parametrize("raw, shape", [
    (b"a,b,c\n1,2\n", (1, 3)),         # short rows are allowed (missing trailing cells)
    (b'a,b\n"1,5",2\n', (1, 2)),       # delimiter inside quotes is not ragged
    (b"a,b\n", (0, 2)),                # header only
])
def test_valid_files_keep_range_index(raw, shape):
    res = parse_csv_file(raw, delimiter=",", filename="ok.csv")
    assert res.error is None and res.df.shape == shape
    assert isinstance(res.df.index, pd.RangeIndex)
