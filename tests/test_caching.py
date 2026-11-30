"""
Tests for ui/cache.py and C-engine parser optimization.
Covers @st.cache_data primitive key caching, C-engine parsing of quoted fields,
and deterministic parity between cached functions and core routines.
"""

import pandas as pd
from core.parsing import parse_csv_file
from core.profiling import (
    get_dataset_overview_metrics,
    get_column_quality_profile,
    get_numeric_column_summary,
    get_categorical_summary,
)
from core.comparison import (
    compare_dataset_structures,
    get_missing_values_comparison,
    compare_records,
)
from ui.cache import (
    load_csv,
    cached_dataset_overview_metrics,
    cached_column_quality_profile,
    cached_numeric_column_summary,
    cached_categorical_summary,
    cached_compare_dataset_structures,
    cached_missing_values_comparison,
    cached_compare_records,
)


def test_c_engine_quoted_commas():
    """Verify C-engine parses fields with embedded commas enclosed in quotes."""
    csv_data = (
        'id,title,description,notes\n'
        '101,"Product, Special Edition","Has a comma, and another, here!","Regular note"\n'
        '102,"Normal Product","Single line note","Done"\n'
    ).encode('utf-8')

    df, err = parse_csv_file(csv_data, delimiter=',', filename='quotes.csv')
    assert err is None
    assert len(df) == 2
    assert len(df.columns) == 4
    assert df.loc[0, "title"] == "Product, Special Edition"
    assert df.loc[0, "description"] == "Has a comma, and another, here!"


def test_load_csv_cache_and_unpacking():
    """Verify load_csv returns ParseResult which unpacks as a tuple and hits cache."""
    csv_data = b"a,b\n1,2\n3,4\n"
    df, err = load_csv(csv_data, delimiter=',', name='test.csv')
    assert err is None
    assert len(df) == 2

    # Second call returns identical cached dataframe
    df2, err2 = load_csv(csv_data, delimiter=',', name='test.csv')
    assert err2 is None
    pd.testing.assert_frame_equal(df, df2)


def test_cached_profiling_matches_core():
    """Verify cached profiling functions match core profiling outputs identically."""
    csv_data = (
        'id,category,score\n'
        '1,Alpha,10\n'
        '2,Beta,20\n'
        '3,Alpha,30\n'
        '4,Beta,  \n'
    ).encode('utf-8')

    core_df, _ = parse_csv_file(csv_data, delimiter=',')
    core_metrics = get_dataset_overview_metrics(core_df)
    cached_metrics = cached_dataset_overview_metrics(csv_data, delimiter=',')
    assert core_metrics == cached_metrics

    core_quality = get_column_quality_profile(core_df)
    cached_quality = cached_column_quality_profile(csv_data, delimiter=',')
    pd.testing.assert_frame_equal(core_quality, cached_quality)

    core_num = get_numeric_column_summary(core_df, "score")
    cached_num = cached_numeric_column_summary(csv_data, delimiter=',', col_name="score")
    assert core_num["valid_count"] == cached_num["valid_count"]
    assert core_num["mean"] == cached_num["mean"]

    core_cat = get_categorical_summary(core_df, "category", "score")
    cached_cat = cached_categorical_summary(csv_data, delimiter=',', category_col="category", numeric_col="score")
    pd.testing.assert_frame_equal(core_cat, cached_cat)


def test_cached_comparison_matches_core():
    """Verify cached comparison functions match core comparison outputs identically."""
    before_csv = b"id,name,role\n001,Alice,Dev\n002,Bob,QA\n"
    after_csv = b"id,name,role\n001,Alice,Lead\n003,Charlie,Ops\n"

    b_df, _ = parse_csv_file(before_csv)
    a_df, _ = parse_csv_file(after_csv)

    core_struct = compare_dataset_structures(b_df, a_df)
    cached_struct = cached_compare_dataset_structures(before_csv, after_csv, delimiter=',')
    assert core_struct == cached_struct

    core_missing = get_missing_values_comparison(b_df, a_df, core_struct["common_cols"])
    cached_missing = cached_missing_values_comparison(before_csv, after_csv, delimiter=',', common_cols=tuple(core_struct["common_cols"]))
    pd.testing.assert_frame_equal(core_missing, cached_missing)

    core_rec = compare_records(b_df, a_df, "id")
    cached_rec = cached_compare_records(before_csv, after_csv, delimiter=',', id_col="id")
    assert core_rec["added_count"] == cached_rec["added_count"]
    assert core_rec["removed_count"] == cached_rec["removed_count"]
    assert core_rec["changed_count"] == cached_rec["changed_count"]
    assert core_rec["unchanged_count"] == cached_rec["unchanged_count"]
    pd.testing.assert_frame_equal(core_rec["diff_dataframe"], cached_rec["diff_dataframe"])
