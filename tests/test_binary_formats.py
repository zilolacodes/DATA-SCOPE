"""Parquet and Excel input: read as raw text, then checked exactly like a CSV."""

import io

import numpy as np
import pandas as pd
import pytest

import datascope_cli
from core.checks import run_checks
from core.parsing import binary_table_kind, detect_delimiter, parse_csv_file, suggest_better_delimiter


def typed_frame():
    return pd.DataFrame({
        "id": ["001", "002", "003", "004"],
        "age": pd.array([25, None, 40, 31], dtype="Int64"),
        "score": [1.5, np.nan, 3.0, 2.25],
        "joined": pd.to_datetime(["2024-01-01", "2024-02-03 10:30", None, "2024-03-01"], format="ISO8601"),
        "flag": [True, False, None, True],
        "label": ["yes", "no", "yes", "no"],
    })


def to_parquet(df) -> bytes:
    b = io.BytesIO()
    df.to_parquet(b)
    return b.getvalue()


def to_xlsx(df) -> bytes:
    b = io.BytesIO()
    df.to_excel(b, index=False)
    return b.getvalue()


def test_kind_detection():
    assert binary_table_kind(to_parquet(typed_frame()), "anything.bin") == "parquet"
    assert binary_table_kind(to_xlsx(typed_frame()), "data.xlsx") == "excel"
    assert binary_table_kind(b"a,b\n1,2\n", "data.csv") is None


def test_parquet_becomes_raw_text():
    res = parse_csv_file(to_parquet(typed_frame()), filename="t.parquet")
    assert res.error is None and res.encoding == "parquet"
    df = res.df
    assert df["id"].tolist() == ["001", "002", "003", "004"]          # leading zeros kept
    assert df["age"].tolist() == ["25", "", "40", "31"]               # null -> empty cell
    assert df["score"].tolist()[1] == ""
    assert df["joined"].tolist()[2] == ""
    assert isinstance(df.index, pd.RangeIndex)
    assert all(df[c].map(type).eq(str).all() for c in df.columns)


def test_parquet_index_is_kept_as_a_column():
    res = parse_csv_file(to_parquet(typed_frame().set_index("id")), filename="t.parquet")
    assert "id" in res.df.columns and res.df["id"].tolist()[0] == "001"


def test_excel_reads_first_sheet_as_text():
    res = parse_csv_file(to_xlsx(typed_frame()), filename="t.xlsx")
    assert res.error is None and res.encoding == "excel"
    assert res.df["id"].tolist() == ["001", "002", "003", "004"]
    assert res.df["age"].tolist()[1] == ""


def test_same_findings_as_csv():
    df = typed_frame()
    csv_res = parse_csv_file(df.to_csv(index=False).encode(), filename="t.csv")
    pq_res = parse_csv_file(to_parquet(df), filename="t.parquet")
    roles = {"target": "label", "id": "id", "time": None}
    a, b = run_checks(csv_res.df, roles), run_checks(pq_res.df, roles)
    assert a.verdict == b.verdict
    assert [i.check for i in a.issues] == [i.check for i in b.issues]


def test_corrupt_parquet_is_a_clear_error():
    res = parse_csv_file(b"PAR1 this is not parquet", filename="bad.parquet")
    assert res.df is None and "Parquet" in res.error


def test_duplicate_headers_rejected_in_excel():
    raw = to_xlsx(pd.DataFrame([[1, 2]], columns=["a", "a"]))
    res = parse_csv_file(raw, filename="d.xlsx")
    assert res.df is None and "duplicate" in res.error.lower()


def test_delimiter_helpers_ignore_binary_files():
    raw = to_parquet(typed_frame())
    assert detect_delimiter(raw) == ","
    assert suggest_better_delimiter(raw, ",") is None


def test_cli_accepts_parquet(tmp_path):
    p = tmp_path / "train.parquet"
    p.write_bytes(to_parquet(typed_frame()))
    code = datascope_cli.main(["check", str(p), "--target", "label", "--id", "id", "--out", str(tmp_path)])
    assert code in (0, 1, 2)
    assert (tmp_path / "train_readiness.html").exists()
    html = (tmp_path / "train_readiness.html").read_text(encoding="utf-8")
    assert "Parquet file" in html


def test_app_check_page_accepts_parquet_upload():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("train.parquet", to_parquet(typed_frame()))
    at.run()
    assert not at.exception
    assert not at.error, [e.value for e in at.error]
    assert any("datascope-verdict-label" in m.value for m in at.markdown)
    assert any("PARQUET FILE" in m.value for m in at.markdown)


def test_raw_text_conversion_ignores_the_index():
    """A sliced or concatenated frame (index 401.., or repeated) must keep every value in place."""
    from core.parsing import _as_raw_text
    df = pd.DataFrame({"a": range(10), "b": list("abcdefghij")})
    sliced = _as_raw_text(df.iloc[4:])
    assert sliced["a"].tolist() == [str(i) for i in range(4, 10)]
    doubled = _as_raw_text(pd.concat([df, df.iloc[:2]]))
    assert doubled["b"].tolist() == list("abcdefghij") + ["a", "b"]
