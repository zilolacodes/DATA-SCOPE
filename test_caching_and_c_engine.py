"""
DATA-SCOPE: Caching & C-Engine Integrity Test Suite
Verifies:
1. pd.read_csv engine="c" parses quoted fields with commas without splitting columns.
2. Leading-zero preservation, NA/null preservation, and zero-mutation guarantees under engine="c".
3. ui.cache pure function wrappers with @st.cache_data keys (file bytes + delimiter).
4. Deterministic equivalence between cached functions and underlying core functions.
"""

import unittest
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
    validate_id_column,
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
    cached_validate_id_column,
    cached_compare_records,
)


class TestCachingAndCEngine(unittest.TestCase):

    def test_01_c_engine_quoted_commas(self):
        """Verify C-engine parses fields with embedded commas enclosed in quotes."""
        csv_data = (
            'id,title,description,notes\n'
            '101,"Product, Special Edition","Has a comma, and another, here!","Regular note"\n'
            '102,"Normal Product","Single line note","Done"\n'
        ).encode('utf-8')

        df, err = parse_csv_file(csv_data, delimiter=',', filename='quotes.csv')
        self.assertIsNone(err)
        self.assertEqual(len(df), 2)
        self.assertEqual(len(df.columns), 4)
        self.assertEqual(df.loc[0, "title"], "Product, Special Edition")
        self.assertEqual(df.loc[0, "description"], "Has a comma, and another, here!")
        print("\n[TEST 1] C-Engine Quoted Commas: PASS")

    def test_02_zero_mutation_and_leading_zeros(self):
        """Verify C-engine retains exact string dtypes, leading zeroes, NA/null values."""
        csv_data = (
            'code,val,literal_na,literal_null\n'
            '00123,050,NA,null\n'
            '00456,100,valid,0\n'
        ).encode('utf-8')

        df, err = parse_csv_file(csv_data, delimiter=',', filename='zeros.csv')
        self.assertIsNone(err)
        self.assertEqual(df.loc[0, "code"], "00123")
        self.assertEqual(df.loc[0, "val"], "050")
        self.assertEqual(df.loc[0, "literal_na"], "NA")
        self.assertEqual(df.loc[0, "literal_null"], "null")
        self.assertEqual(df.loc[1, "literal_null"], "0")
        # Ensure all columns remain string dtypes
        for col in df.columns:
            self.assertTrue(pd.api.types.is_string_dtype(df[col]))
            self.assertIsInstance(df.loc[0, col], str)
        print("[TEST 2] Zero Mutation & Leading Zeros: PASS")

    def test_03_load_csv_cache_and_unpacking(self):
        """Verify load_csv returns ParseResult which unpacks as a tuple (df, err)."""
        csv_data = 'a,b\n1,2\n3,4\n'.encode('utf-8')
        df, err = load_csv(csv_data, delimiter=',', name='test.csv')
        self.assertIsNone(err)
        self.assertEqual(len(df), 2)

        # Second call returns from cache
        df2, err2 = load_csv(csv_data, delimiter=',', name='test.csv')
        self.assertIsNone(err2)
        self.assertEqual(len(df2), 2)
        pd.testing.assert_frame_equal(df, df2)
        print("[TEST 3] load_csv Unpacking & Cache Hit: PASS")

    def test_04_cached_profiling_matches_core(self):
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
        self.assertEqual(core_metrics, cached_metrics)

        core_quality = get_column_quality_profile(core_df)
        cached_quality = cached_column_quality_profile(csv_data, delimiter=',')
        pd.testing.assert_frame_equal(core_quality, cached_quality)

        core_num = get_numeric_column_summary(core_df, "score")
        cached_num = cached_numeric_column_summary(csv_data, delimiter=',', col_name="score")
        self.assertEqual(core_num["valid_count"], cached_num["valid_count"])
        self.assertEqual(core_num["mean"], cached_num["mean"])

        core_cat = get_categorical_summary(core_df, "category", "score")
        cached_cat = cached_categorical_summary(csv_data, delimiter=',', category_col="category", numeric_col="score")
        pd.testing.assert_frame_equal(core_cat, cached_cat)
        print("[TEST 4] Cached Profiling Deterministic Equivalence: PASS")

    def test_05_cached_comparison_matches_core(self):
        """Verify cached comparison functions match core comparison outputs identically."""
        before_csv = 'id,name,role\n001,Alice,Dev\n002,Bob,QA\n'.encode('utf-8')
        after_csv = 'id,name,role\n001,Alice,Lead\n003,Charlie,Ops\n'.encode('utf-8')

        b_df, _ = parse_csv_file(before_csv)
        a_df, _ = parse_csv_file(after_csv)

        core_struct = compare_dataset_structures(b_df, a_df)
        cached_struct = cached_compare_dataset_structures(before_csv, after_csv, delimiter=',')
        self.assertEqual(core_struct, cached_struct)

        core_missing = get_missing_values_comparison(b_df, a_df, core_struct["common_cols"])
        cached_missing = cached_missing_values_comparison(before_csv, after_csv, delimiter=',', common_cols=tuple(core_struct["common_cols"]))
        pd.testing.assert_frame_equal(core_missing, cached_missing)

        core_rec = compare_records(b_df, a_df, "id")
        cached_rec = cached_compare_records(before_csv, after_csv, delimiter=',', id_col="id")
        self.assertEqual(core_rec["added_count"], cached_rec["added_count"])
        self.assertEqual(core_rec["removed_count"], cached_rec["removed_count"])
        self.assertEqual(core_rec["changed_count"], cached_rec["changed_count"])
        self.assertEqual(core_rec["unchanged_count"], cached_rec["unchanged_count"])
        pd.testing.assert_frame_equal(core_rec["diff_dataframe"], cached_rec["diff_dataframe"])
        print("[TEST 5] Cached Comparison Deterministic Equivalence: PASS")


if __name__ == '__main__':
    unittest.main()
