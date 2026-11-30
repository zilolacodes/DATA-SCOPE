"""
Data-Scope CSV Parsing Data Integrity Test Suite
Verifies:
1. BOM handling (UTF-8-SIG first): Header "ID" from Excel "CSV UTF-8" file equals exactly "ID".
2. Cyrillic Windows-1251 handling: Decodes correctly with "Тошкент" preserved, encoding returned as cp1251.
3. Duplicate headers guard: Raw header "a,a,b" raises descriptive error instead of silently renaming to "a.1".
4. Blank headers guard: Raw header "a,,b" raises descriptive error naming the blank column.
5. Zero-mutation guarantees: "001", "NA", "null", "   " preserved exactly without string coercion or stripping.
"""

import sys
import unittest
sys.stdout.reconfigure(encoding="utf-8")

from core.parsing import parse_csv_file, ParseResult
from ui.cache import load_csv


class TestParsingIntegrity(unittest.TestCase):

    def test_01_bom_handling_first_column_exact_id(self):
        """
        Verify that Excel 'CSV UTF-8' files with a leading UTF-8 BOM (\xef\xbb\xbf)
        decode with UTF-8-SIG so the first header is exactly 'ID', not '\ufeffID'.
        """
        excel_csv_bytes = b"\xef\xbb\xbfID,name,score\n101,Alice,98\n102,Bob,85\n"
        res = parse_csv_file(excel_csv_bytes, delimiter=",", filename="excel_bom.csv")

        self.assertIsNone(res.error)
        self.assertIsNotNone(res.df)
        self.assertEqual(res.encoding, "utf-8-sig")

        # Prove that the first column name is exactly "ID"
        first_col = res.df.columns[0]
        self.assertEqual(first_col, "ID")
        self.assertFalse(first_col.startswith("\ufeff"))
        self.assertEqual(len(first_col), 2)
        print("\n[PASS] Test 1: BOM file -> first column name is 'ID' exactly (not '\\ufeffID').")

    def test_02_cp1251_cyrillic_roundtrip(self):
        """
        Verify that Windows-1251 files containing Cyrillic characters (e.g. 'Тошкент')
        decode accurately under cp1251, return encoding as 'cp1251', and round-trip text.
        """
        cyrillic_text = "city,country,population\nТошкент,Узбекистан,3000000\nМосква,Россия,13000000\n"
        cp1251_bytes = cyrillic_text.encode("cp1251")

        res = parse_csv_file(cp1251_bytes, delimiter=",", filename="cyrillic.csv")

        self.assertIsNone(res.error)
        self.assertIsNotNone(res.df)
        self.assertEqual(res.encoding, "cp1251")
        self.assertEqual(res.df.loc[0, "city"], "Тошкент")
        self.assertEqual(res.df.loc[0, "country"], "Узбекистан")
        self.assertEqual(res.df.loc[1, "city"], "Москва")
        print("[PASS] Test 2: cp1251 file with 'Тошкент' -> value round-trips exactly.")

    def test_03_duplicate_headers_error(self):
        """
        Verify that duplicate headers (e.g. 'a,a,b') trigger a clear descriptive error
        naming the duplicate column, rather than pandas silently renaming to 'a.1'.
        """
        dup_header_bytes = b"a,a,b\n1,2,3\n4,5,6\n"
        res = parse_csv_file(dup_header_bytes, delimiter=",", filename="dup_headers.csv")

        self.assertIsNone(res.df)
        self.assertIsNotNone(res.error)
        self.assertIn("duplicate", res.error.lower())
        self.assertIn("'a'", res.error)
        print(f"[PASS] Test 3: header 'a,a,b' -> rejected with error: {res.error}")

    def test_04_blank_headers_error_naming_column(self):
        """
        Verify that blank headers (e.g. 'a,,b') trigger a clear descriptive error
        naming the blank column position, rather than pandas silently creating 'Unnamed: 1'.
        """
        blank_header_bytes = b"a,,b\n1,2,3\n4,5,6\n"
        res = parse_csv_file(blank_header_bytes, delimiter=",", filename="blank_headers.csv")

        self.assertIsNone(res.df)
        self.assertIsNotNone(res.error)
        self.assertIn("blank", res.error.lower())
        self.assertIn("column 2", res.error.lower())
        print(f"[PASS] Test 4: header 'a,,b' -> rejected with error: {res.error}")

    def test_05_strict_zero_mutation_preserved(self):
        """
        Verify that '001', 'NA', 'null', and '   ' are still preserved exactly as raw strings.
        """
        zero_mutation_bytes = b"code,status,val,spaces\n001,NA,null,   \n002,active,0,  abc  \n"
        res = parse_csv_file(zero_mutation_bytes, delimiter=",", filename="zero_mutation.csv")

        self.assertIsNone(res.error)
        self.assertIsNotNone(res.df)
        df = res.df

        # Leading zeroes
        self.assertEqual(df.loc[0, "code"], "001")
        self.assertEqual(df.loc[1, "code"], "002")

        # Literal NA and null strings
        self.assertEqual(df.loc[0, "status"], "NA")
        self.assertEqual(df.loc[0, "val"], "null")
        self.assertEqual(df.loc[1, "val"], "0")

        # Whitespace preservation
        self.assertEqual(df.loc[0, "spaces"], "   ")
        self.assertEqual(df.loc[1, "spaces"], "  abc  ")
        print("[PASS] Test 5: '001', 'NA', 'null', '   ' still preserved exactly.")

    def test_06_unpacking_backwards_compatibility(self):
        """
        Verify that parse_csv_file supports both 2-element and 3-element unpacking.
        """
        csv_bytes = b"id,val\n1,10\n"

        # 3-element unpacking
        df3, err3, enc3 = parse_csv_file(csv_bytes)
        self.assertIsNotNone(df3)
        self.assertIsNone(err3)
        self.assertEqual(enc3, "utf-8-sig")

        # 2-element unpacking
        df2, err2 = parse_csv_file(csv_bytes)
        self.assertIsNotNone(df2)
        self.assertIsNone(err2)
        print("[PASS] Test 6: ParseResult supports both 2-element and 3-element unpacking.")


if __name__ == "__main__":
    unittest.main()
