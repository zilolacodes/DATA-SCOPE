"""The fast (vectorized) code paths must give exactly the same answers as the simple ones."""

import numpy as np
import pandas as pd

from core.comparison import compare_records, prepare_diff_export_csv, sanitize_cell_for_csv_export
from core.parsing import (_FAST_PREDICATES, is_missing_cell, is_ordinary_empty, is_space_only_string,
                          predicate_mask)
from core.profiling import get_categorical_summary, get_column_quality_profile, is_numeric_column

AWKWARD = ["", " ", "\t", "\n", "\x0b", "\x0c", "\x1c", "\x1f", "\x85", "\xa0", " ", "　", "​",
           "a", " a ", "0", "NA", None, np.nan, pd.NA, 0, 1.5, True, b" ", "  　 "]


def test_fast_predicates_match_the_originals_on_awkward_values():
    values = np.array(AWKWARD, dtype=object)
    for pred, fast in _FAST_PREDICATES.items():
        assert fast(values).tolist() == [bool(pred(v)) for v in values], pred.__name__


def test_predicate_mask_matches_elementwise_apply():
    s = pd.Series(AWKWARD * 50, dtype=object)
    for pred in (is_ordinary_empty, is_space_only_string, is_missing_cell, lambda v: str(v).startswith("a")):
        assert predicate_mask(s, pred).tolist() == s.apply(pred).astype(bool).tolist()
    s = pd.Series(["x", " ", ""] * 10, dtype="str")       # pandas string dtype path
    assert predicate_mask(s, is_space_only_string).tolist() == [False, True, False] * 10


def test_profile_numeric_types_agree_with_is_numeric_column():
    rng = np.random.default_rng(0)
    n = 400
    df = pd.DataFrame({"i": rng.integers(0, 9, n).astype(str), "f": rng.normal(size=n).round(2).astype(str),
                       "m": rng.choice(["1", "x", " ", ""], n), "t": rng.choice(["a", "b"], n), "e": [""] * n})
    for ds in (".", ","):
        q = get_column_quality_profile(df, ds)
        from_profile = [c for c, k in zip(q["Column Name"], q["Data Type"]) if k in {"Integer", "Decimal / Float"}]
        assert from_profile == [c for c in df.columns if is_numeric_column(df[c], ds)[0]]


def test_categorical_labels_for_missing_cells():
    df = pd.DataFrame({"c": ["a", "", "  ", None, "b", "a"]}, dtype=object)
    summary = get_categorical_summary(df, "c")
    labels = summary.iloc[:, 0].tolist() if isinstance(summary, pd.DataFrame) else None
    if labels is not None:
        assert "(Missing / Blank)" in labels and "a" in labels


def test_compare_records_details():
    b = pd.DataFrame({"id": ["001", "002", "003", "004"], "x": ["1", "2", "3", None], "y": ["a", "b", "c", "d"]},
                     dtype=object)
    a = pd.DataFrame({"id": ["003", "001", "005", "004"], "x": ["3", "9", "5", "None"], "y": ["c", "a", "e", "d"]},
                     dtype=object)
    r = compare_records(b, a, "id")
    assert (r["added_count"], r["removed_count"], r["changed_count"], r["unchanged_count"]) == (1, 1, 1, 2)
    df = r["diff_dataframe"]
    assert df["Record ID"].tolist() == ["005", "002", "003", "001", "004"]     # added, removed, then AFTER order
    assert df.loc[df["Record ID"] == "001", "Field Modifications"].item() == "`x`: '1' -> '9'"
    assert df.loc[df["Record ID"] == "004", "Raw Status"].item() == "Unchanged"   # None and "None" read the same


def test_export_sanitising_matches_cell_by_cell():
    df = pd.DataFrame({"c": ["=SUM(A1)", "+3.2", "-5", "-x", "@a", "\tz", "\rq", "", None, np.nan, "ok", "+inf",
                             "-1_0", 7, 1.5]})
    expected = df.map(sanitize_cell_for_csv_export).to_csv(index=False).encode("utf-8-sig")
    assert prepare_diff_export_csv(df) == expected
