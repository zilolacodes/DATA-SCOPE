"""
Regression tests for defects found during the full-application bug sweep.

Each test maps to one fixed defect and fails against the pre-fix code.
"""

import altair as alt
import pandas as pd
import pytest

from core.comparison import (
    compare_dataset_structures,
    get_missing_values_comparison,
    validate_id_column,
)
from core.parsing import (
    count_missing_cells,
    count_predicate,
    is_space_only_string,
    parse_csv_file,
    predicate_mask,
)
from core.profiling import (
    get_categorical_summary,
    get_column_quality_profile,
    get_dataset_overview_metrics,
    get_histogram_spec,
    get_space_only_rows,
)
from core.report import build_comparison_audit_report


def _parse(text: str, delimiter: str = ","):
    res = parse_csv_file(text.encode("utf-8"), delimiter=delimiter)
    assert res.error is None, res.error
    return res.df


# ---------------------------------------------------------------------------
# Defect 1: header-only (zero-row) datasets crashed the whole workspace.
# series.apply() on an empty object column returns an object Series whose
# .sum() is '' rather than 0, so int(mask.sum()) raised ValueError.
# ---------------------------------------------------------------------------
EMPTY = pd.DataFrame({"a": [], "b": []}, dtype=str)


def test_count_missing_cells_handles_zero_row_dataframe():
    assert count_missing_cells(EMPTY) == {
        "empty_nan": 0,
        "space_only": 0,
        "total_missing": 0,
    }


def test_overview_metrics_handle_zero_row_dataframe():
    metrics = get_dataset_overview_metrics(EMPTY)
    assert metrics["total_rows"] == 0
    assert metrics["total_cols"] == 2
    assert metrics["total_missing_cells"] == 0


def test_quality_profile_handles_zero_row_dataframe():
    profile = get_column_quality_profile(EMPTY)
    assert len(profile) == 2
    assert profile["Total Missing"].tolist() == [0, 0]


def test_space_only_rows_handles_zero_row_dataframe():
    assert get_space_only_rows(EMPTY).empty


def test_structure_comparison_handles_zero_row_datasets():
    struct = compare_dataset_structures(EMPTY, EMPTY)
    assert struct["before_rows"] == struct["after_rows"] == 0
    assert struct["delta_missing"] == 0


def test_missing_values_comparison_handles_zero_row_datasets():
    table = get_missing_values_comparison(EMPTY, EMPTY, ["a", "b"])
    assert table["BEFORE Missing"].tolist() == [0, 0]
    assert table["AFTER Missing"].tolist() == [0, 0]


def test_validate_id_column_handles_zero_row_datasets():
    is_valid, err = validate_id_column(EMPTY, EMPTY, "a")
    assert is_valid is True
    assert err is None


def test_predicate_helpers_return_bool_dtype():
    mask = predicate_mask(EMPTY["a"], is_space_only_string)
    assert mask.dtype == bool
    assert count_predicate(EMPTY["a"], is_space_only_string) == 0

    populated = pd.Series(["x", "   ", ""], dtype=str)
    assert predicate_mask(populated, is_space_only_string).dtype == bool
    assert count_predicate(populated, is_space_only_string) == 1


# ---------------------------------------------------------------------------
# Defect 2: a dataset column named exactly like a generated aggregate column
# produced two identically named columns, crashing chart rendering with a
# duplicate-column error.
# ---------------------------------------------------------------------------
def test_categorical_count_label_never_collides_with_category_column():
    df = _parse("Record Count,amount\nalpha,10\nbeta,20\nalpha,30\n")
    summary = get_categorical_summary(df, "Record Count")
    assert list(summary.columns) == ["Record Count", "Record Count (aggregate)"]
    assert summary.columns.is_unique


def test_categorical_sum_label_never_collides_with_category_column():
    df = _parse("Sum of amount,amount\nx,1\ny,2\n")
    summary = get_categorical_summary(df, "Sum of amount", "amount")
    assert summary.columns.is_unique
    assert summary.columns[0] == "Sum of amount"


def test_categorical_labels_unchanged_when_no_collision():
    df = _parse("city,amount\nKhiva,1\nNukus,2\n")
    assert list(get_categorical_summary(df, "city").columns) == ["city", "Record Count"]
    assert list(get_categorical_summary(df, "city", "amount").columns) == [
        "city",
        "Sum of amount",
    ]


# ---------------------------------------------------------------------------
# Defect 3: Altair "name:N" shorthand broke on real column names. A column
# named "a:b" raised ValueError; "user.id" was read as a nested field path and
# silently rendered an empty chart. Charts must address fields explicitly.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("category_col", ["a:b", "user.id", "price[usd]", "plain"])
def test_chart_encoding_resolves_awkward_column_names(category_col):
    df = _parse("user.id,price[usd],a:b,plain,qty\n1,10.5,x,p,3\n2,20.25,y,q,4\n")
    summary = get_categorical_summary(df, category_col, "qty")
    value_col = summary.columns[1]

    spec = (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X(field=category_col, type="nominal", sort="-y"),
            y=alt.Y(field=value_col, type="quantitative"),
            tooltip=[
                alt.Tooltip(field=category_col, type="nominal"),
                alt.Tooltip(field=value_col, type="quantitative"),
            ],
        )
        .to_dict()
    )

    assert spec["encoding"]["x"]["field"] == category_col
    assert spec["encoding"]["y"]["field"] == value_col


# ---------------------------------------------------------------------------
# Defect 4: the Markdown audit report read 'Missing Shift' and 'Direction',
# but the missingness table emits 'Delta' and 'Quality Trend', so both report
# columns were always blank.
# ---------------------------------------------------------------------------
def test_audit_report_fills_missing_shift_and_direction():
    before = _parse("row_id,age\nA,20\nB,\n")
    after = _parse("row_id,age\nA,20\nB,21\n")
    struct = compare_dataset_structures(before, after)
    missingness = get_missing_values_comparison(before, after, struct["common_cols"])

    report = build_comparison_audit_report(
        before_name="before.csv",
        after_name="after.csv",
        before_bytes=b"x",
        after_bytes=b"y",
        before_encoding="utf-8",
        after_encoding="utf-8",
        delimiter=",",
        structure_diff=struct,
        missingness_df=missingness,
        record_results=None,
    )

    age_row = next(ln for ln in report.splitlines() if ln.startswith("| `age`"))
    cells = [c.strip() for c in age_row.strip("|").split("|")]
    assert cells[3] == "-1", f"missing shift not rendered: {age_row}"
    assert "Decreased" in cells[4], f"direction not rendered: {age_row}"
    assert "|  |  |" not in age_row


# ---------------------------------------------------------------------------
# Defect 5: the discrete 1-bar-per-value histogram path cast values to int.
# Non-finite or out-of-int64 magnitudes must not reach it.
# ---------------------------------------------------------------------------
def test_histogram_avoids_discrete_path_for_non_castable_values():
    huge = pd.Series([1e308, -1e308, 0.0])
    assert get_histogram_spec(huge)["mode"] == "binned"

    infinite = pd.Series([float("inf"), 1.0, 2.0])
    assert get_histogram_spec(infinite)["mode"] == "binned"


def test_histogram_keeps_discrete_path_for_small_integers():
    spec = get_histogram_spec(pd.Series([1.0, 2.0, 2.0, 3.0]))
    assert spec["mode"] == "discrete"
    assert spec["is_integer"] is True
    assert spec["unique_count"] == 3


# ---------------------------------------------------------------------------
# Defect 6: ParseResult's backwards-compatible short unpacking read raw
# bytecode, which CPython rewrites for hot loops. It must stay correct when
# the call site is executed enough times to be specialized.
# ---------------------------------------------------------------------------
def test_short_unpacking_survives_repeated_hot_calls():
    csv_bytes = b"id,name\n001,Amina\n002,Bek\n"

    for _ in range(2000):
        df2, err2 = parse_csv_file(csv_bytes)
        assert err2 is None
        assert df2 is not None

    for _ in range(2000):
        df3, err3, enc3 = parse_csv_file(csv_bytes)
        assert err3 is None
        assert enc3 == "utf-8-sig"

    res = parse_csv_file(csv_bytes)
    df4, err4, enc4, delim4 = res
    assert delim4 == ","
    assert df4["id"].tolist() == ["001", "002"]
