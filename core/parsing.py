"""
Data-Scope CSV Parsing & Data Integrity Engine
Strict Zero-Mutation, Leading-Zero Preservation, BOM Handling,
Encoding Detection, Duplicate/Blank Header Guards, and Custom Missing-Value Taxonomy
"""

import csv
import io
import sys
import dis
from collections import namedtuple
from typing import Dict, Any, Optional
import numpy as np
import pandas as pd


MAX_FILE_SIZE_BYTES = 200 * 1024 * 1024  # 200 MB


class ParseResult(namedtuple("ParseResult", ["df", "error", "encoding", "delimiter"])):
    """
    Result container for CSV parsing.
    Supports:
    - Attribute access (.df, .error, .encoding, .delimiter)
    - 4-element unpacking (df, err, enc, delim = parse_csv_file(...))
    - Backwards-compatible 3-element unpacking (df, err, enc = parse_csv_file(...))
    - Backwards-compatible 2-element unpacking (df, err = parse_csv_file(...))
    """
    __slots__ = ()

    def __new__(
        cls,
        df: Optional[pd.DataFrame] = None,
        error: Optional[str] = None,
        encoding: Optional[str] = None,
        delimiter: Optional[str] = None,
    ):
        return super().__new__(cls, df, error, encoding, delimiter)

    @staticmethod
    def _requested_unpack_width() -> Optional[int]:
        """
        Inspect the calling instruction to see how many names the caller is
        unpacking into, so 2- and 3-element unpacking stays supported.

        Uses dis.get_instructions(adaptive=False) rather than indexing co_code
        directly: CPython rewrites hot UNPACK_SEQUENCE into specialized opcodes
        (UNPACK_SEQUENCE_TWO_TUPLE and friends) and encodes large arguments with
        EXTENDED_ARG, both of which defeat a raw bytecode read and would silently
        fall through to 4-element unpacking.
        """
        try:
            frame = sys._getframe(2)
            lasti = frame.f_lasti
            for instr in dis.get_instructions(frame.f_code, adaptive=False):
                if instr.offset == lasti and instr.opname == "UNPACK_SEQUENCE":
                    return instr.argval
        except Exception:
            pass
        return None

    def __iter__(self):
        width = self._requested_unpack_width()
        if width == 2:
            yield self.df
            yield self.error
            return
        if width == 3:
            yield self.df
            yield self.error
            yield self.encoding
            return
        yield self.df
        yield self.error
        yield self.encoding
        yield self.delimiter


CANDIDATE_DELIMITERS = (",", ";", "\t", "|")
DELIMITER_NAMES = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}


def _sample_text(raw_bytes: bytes, limit: int = 64 * 1024) -> str:
    """Decode the start of a file for structural sniffing (never for the data)."""
    sample = raw_bytes[:limit]
    try:
        return sample.decode("utf-8-sig")
    except UnicodeDecodeError:
        return sample.decode("latin-1", errors="replace")


def _field_profile(text: str, delimiter: str, max_lines: int = 60):
    """(most common field count, share of lines with that count) for a delimiter."""
    counts = []
    try:
        for i, row in enumerate(csv.reader(io.StringIO(text), delimiter=delimiter)):
            if i >= max_lines:
                break
            if row:
                counts.append(len(row))
    except csv.Error:
        return 1, 0.0
    if not counts:
        return 1, 0.0
    mode = max(set(counts), key=counts.count)
    return mode, counts.count(mode) / len(counts)


def suggest_better_delimiter(raw_bytes: bytes, used_delimiter: str) -> Optional[Dict[str, Any]]:
    """
    Catch a file read with the wrong delimiter.

    Reading a comma-separated file with ';' or a tab does not fail - it silently
    puts each whole line into ONE column, and every downstream view (tables,
    charts, tooltips) inherits that. Returns a suggestion only when the used
    delimiter yields a single column AND another candidate splits the same lines
    into a consistent multi-column table:

        {"delimiter": ",", "name": "comma", "columns": 21}
    """
    if not raw_bytes or binary_table_kind(raw_bytes):
        return None
    text = _sample_text(raw_bytes)
    used_mode, _ = _field_profile(text, used_delimiter)
    if used_mode > 1:
        return None
    best = None
    for candidate in CANDIDATE_DELIMITERS:
        if candidate == used_delimiter:
            continue
        mode, consistency = _field_profile(text, candidate)
        if mode >= 2 and consistency >= 0.9 and (best is None or mode > best["columns"]):
            best = {"delimiter": candidate, "name": DELIMITER_NAMES[candidate], "columns": mode}
    return best


def detect_delimiter(file_bytes_or_buffer: Any) -> str:
    """
    Auto-detect CSV delimiter using csv.Sniffer on the first 64 KB of the file.
    Falls back to ',' if sniffing fails or no valid delimiter is identified.
    """
    if hasattr(file_bytes_or_buffer, "getvalue"):
        raw_bytes = file_bytes_or_buffer.getvalue()
    elif hasattr(file_bytes_or_buffer, "read"):
        pos = file_bytes_or_buffer.tell() if hasattr(file_bytes_or_buffer, "tell") else 0
        raw_bytes = file_bytes_or_buffer.read()
        if hasattr(file_bytes_or_buffer, "seek"):
            file_bytes_or_buffer.seek(pos)
    elif isinstance(file_bytes_or_buffer, bytes):
        raw_bytes = file_bytes_or_buffer
    else:
        return ","

    sample_bytes = raw_bytes[:64 * 1024]
    if not sample_bytes or binary_table_kind(raw_bytes):
        return ","

    try:
        sample_text = sample_bytes.decode("utf-8-sig", errors="replace")
    except Exception:
        try:
            sample_text = sample_bytes.decode("cp1251", errors="replace")
        except Exception:
            sample_text = sample_bytes.decode("latin-1", errors="replace")

    sniffed = ","
    try:
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample_text, delimiters=[",", ";", "\t", "|"])
        if dialect and dialect.delimiter:
            sniffed = dialect.delimiter
    except Exception:
        pass

    # Verify the guess: if it leaves the file as a single column while another
    # delimiter splits it cleanly, the sniffer was wrong - use the better one.
    better = suggest_better_delimiter(raw_bytes, sniffed)
    return better["delimiter"] if better else sniffed


def is_space_only_string(val: Any) -> bool:
    """Return True if val is a string with length > 0 containing only whitespace."""
    if isinstance(val, str):
        return len(val) > 0 and val.strip() == ""
    return False


def is_ordinary_empty(val: Any) -> bool:
    """Return True if val is None, pd.NA, or an empty string."""
    if val is None or pd.isna(val):
        return True
    if isinstance(val, str):
        return val == ""
    return False


def is_missing_cell(val: Any) -> bool:
    """
    Classify whether a cell is missing per Data-Scope taxonomy.
    - True: Empty string, None, or whitespace-only ('   ').
    - False: Valid values including 0, '0', literal 'NA', and literal 'null'.
    """
    if is_ordinary_empty(val):
        return True
    if is_space_only_string(val):
        return True
    return False


def predicate_mask(series: pd.Series, predicate: Any) -> pd.Series:
    """
    Apply a boolean predicate elementwise and return a strictly bool-dtype mask.

    Series.apply on an object-dtype column returns an object-dtype result. For an
    empty column that object result sums to '' rather than 0, so int(mask.sum())
    raised ValueError on header-only (zero-row) datasets. Casting to bool keeps
    the mask numerically summable and indexable for every column length.
    """
    if len(series) == 0:
        return pd.Series([], dtype=bool, index=series.index)
    # The predicate depends only on the cell value, so evaluate it once per distinct
    # value and map the answers back: identical result, far fewer Python calls
    # (a 300,000-row column with 5 distinct values needs 5 calls, not 300,000).
    codes, uniques = pd.factorize(series, use_na_sentinel=False)
    fast = _FAST_PREDICATES.get(predicate)
    if fast is not None:
        answers = fast(np.asarray(uniques, dtype=object))
    else:
        answers = np.fromiter((bool(predicate(u)) for u in uniques), dtype=bool, count=len(uniques))
    return pd.Series(answers[codes], index=series.index, dtype=bool)


def _vector_parts(values: np.ndarray):
    """(is_str, is_na, as_str) for an object array; as_str holds '' for non-strings."""
    na = pd.isna(values)
    if pd.api.types.infer_dtype(values, skipna=True) in ("string", "empty"):
        is_str = ~na                      # every non-missing value is text (always true for CSV columns)
    else:
        is_str = np.fromiter((isinstance(v, str) for v in values), dtype=bool, count=len(values))
    is_na = na & ~is_str
    as_str = pd.Series(np.where(is_str, values, ""), dtype=object)
    return is_str, is_na, as_str


def _fast_ordinary_empty(values: np.ndarray) -> np.ndarray:
    """Same answers as is_ordinary_empty, for many values at once."""
    is_str, is_na, as_str = _vector_parts(values)
    return is_na | (is_str & (as_str == "").to_numpy())


def _fast_space_only(values: np.ndarray) -> np.ndarray:
    """Same answers as is_space_only_string (Python's str.strip rules), for many values at once."""
    is_str, _, as_str = _vector_parts(values)
    stripped = as_str.str.strip().to_numpy()            # object dtype: Python str.strip per value
    return is_str & (as_str != "").to_numpy() & (stripped == "")


def _fast_missing(values: np.ndarray) -> np.ndarray:
    return _fast_ordinary_empty(values) | _fast_space_only(values)


_FAST_PREDICATES = {
    is_ordinary_empty: _fast_ordinary_empty,
    is_space_only_string: _fast_space_only,
    is_missing_cell: _fast_missing,
}


def count_predicate(series: pd.Series, predicate: Any) -> int:
    """Count cells in a series satisfying a boolean predicate (0 for empty columns)."""
    return int(predicate_mask(series, predicate).sum())


def count_missing_cells(df: pd.DataFrame) -> Dict[str, int]:
    """
    Count ordinary empty cells, space-only cells, and total missing cells
    without mutating the underlying dataframe.
    """
    empty_nan_count = 0
    space_only_count = 0

    for col in df.columns:
        col_series = df[col]
        # Count ordinary empty
        empty_mask = (col_series.isna() | (col_series == "")).astype(bool)
        empty_nan_count += int(empty_mask.sum())

        # Count space-only cells
        space_only_count += count_predicate(col_series, is_space_only_string)

    total_missing = empty_nan_count + space_only_count
    return {
        "empty_nan": empty_nan_count,
        "space_only": space_only_count,
        "total_missing": total_missing,
    }


# ------------------------------------------------------------------------------
# Parquet and Excel
# ------------------------------------------------------------------------------
SUPPORTED_EXTENSIONS = ["csv", "tsv", "txt", "parquet", "pq", "xlsx"]
PARQUET_MAGIC = b"PAR1"
ZIP_MAGIC = b"PK\x03\x04"  # .xlsx is a zip archive


def binary_table_kind(raw_bytes: bytes, filename: str = "") -> Optional[str]:
    """'parquet', 'excel' or None (text). Decided by content first, then by extension."""
    name = (filename or "").lower()
    if raw_bytes[:4] == PARQUET_MAGIC or name.endswith((".parquet", ".pq")):
        return "parquet"
    if raw_bytes[:4] == ZIP_MAGIC and (name.endswith(".xlsx") or not name.endswith((".csv", ".tsv", ".txt"))):
        return "excel"
    return None


def _as_raw_text(df: pd.DataFrame) -> pd.DataFrame:
    """
    Typed columns -> the text a CSV export would hold, so every check sees the same
    kind of frame regardless of format. Nulls become empty cells; values are not
    rounded, trimmed or re-coded.
    """
    out = {}
    for col in df.columns:
        s = df[col]
        # .to_numpy(): a repeated or non-default index (e.g. after pd.concat) must not re-align rows.
        out[str(col)] = s.astype("string").fillna("").astype(str).to_numpy()
    return pd.DataFrame(out, index=pd.RangeIndex(len(df)))


def _check_headers(columns, kind: str) -> Optional[str]:
    names = [str(c) for c in columns]
    blank = [i + 1 for i, c in enumerate(names) if not c.strip() or c.startswith("Unnamed:")]
    if blank:
        return f"{kind} file has blank column name(s) at " + ", ".join(f"column {p}" for p in blank) + "."
    seen, dups = set(), []
    for c in names:
        if c.strip() in seen and c.strip() not in dups:
            dups.append(c.strip())
        seen.add(c.strip())
    if dups:
        return f"{kind} file has duplicate column name(s): " + ", ".join(repr(c) for c in dups) + "."
    return None


def _parse_binary_table(raw_bytes: bytes, kind: str) -> ParseResult:
    label = "Parquet" if kind == "parquet" else "Excel"
    try:
        if kind == "parquet":
            frame = pd.read_parquet(io.BytesIO(raw_bytes))
            if not isinstance(frame.index, pd.RangeIndex):
                frame = frame.reset_index()     # a stored index is data too
        else:
            try:
                import openpyxl  # noqa: F401
            except ImportError:
                return ParseResult(df=None, error="Reading Excel files needs the openpyxl package. "
                                   "Install it with:  pip install openpyxl", encoding="excel", delimiter=None)
            # Check the header row as written: pandas would silently rename a repeated "a" to "a.1".
            header = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=0, header=None, nrows=1, dtype=str)
            raw_names = ["" if pd.isna(v) else str(v) for v in (header.iloc[0].tolist() if len(header) else [])]
            problem = _check_headers(raw_names, "Excel")
            if problem:
                return ParseResult(df=None, error=problem, encoding=kind, delimiter=None)
            # First sheet; every cell read as text so IDs like 001 keep their zeros.
            frame = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=0, dtype=str, keep_default_na=False)
    except Exception as exc:
        return ParseResult(df=None, error=f"Could not read the {label} file: {exc}", encoding=kind, delimiter=None)
    problem = _check_headers(frame.columns, label)
    if problem:
        return ParseResult(df=None, error=problem, encoding=kind, delimiter=None)
    return ParseResult(df=_as_raw_text(frame), error=None, encoding=kind, delimiter=None)


def parse_csv_file(
    file_bytes_or_buffer: Any,
    delimiter: str = ",",
    filename: str = "dataset.csv"
) -> ParseResult:
    """
    Parse a CSV file with string-preservation, zero mutation, strict 5 MB check,
    BOM handling (utf-8-sig first), Cyrillic-aware cp1251 fallback,
    auto-delimiter detection (via csv.Sniffer), and duplicate/blank column header guards.
    Returns ParseResult(df, error, encoding, delimiter).
    """
    detected_encoding = None
    actual_delim = "," if delimiter in ("auto", "Auto-detect", None) else delimiter
    try:
        # Extract raw bytes
        if hasattr(file_bytes_or_buffer, "getvalue"):
            raw_bytes = file_bytes_or_buffer.getvalue()
        elif hasattr(file_bytes_or_buffer, "read"):
            pos = file_bytes_or_buffer.tell() if hasattr(file_bytes_or_buffer, "tell") else 0
            raw_bytes = file_bytes_or_buffer.read()
            if hasattr(file_bytes_or_buffer, "seek"):
                file_bytes_or_buffer.seek(pos)
        elif isinstance(file_bytes_or_buffer, bytes):
            raw_bytes = file_bytes_or_buffer
        else:
            return ParseResult(df=None, error="Invalid file buffer provided.", encoding=None, delimiter=actual_delim)

        # Enforce 5 MB maximum limit
        if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
            mb_size = len(raw_bytes) / (1024 * 1024)
            return ParseResult(df=None, error=f"This file is {mb_size:.1f} MB; the limit is {MAX_FILE_SIZE_BYTES / (1024 * 1024):.0f} MB.", encoding=None, delimiter=actual_delim)

        if len(raw_bytes) == 0:
            return ParseResult(df=None, error="Uploaded file is empty (0 bytes).", encoding=None, delimiter=actual_delim)

        # Parquet and Excel: typed formats, read and converted to the same raw-text frame.
        table_kind = binary_table_kind(raw_bytes, filename)
        if table_kind:
            return _parse_binary_table(raw_bytes, table_kind)

        # Resolve auto-delimiter if requested
        if delimiter in ("auto", "Auto-detect", None):
            actual_delim = detect_delimiter(raw_bytes)

        # Decode order: utf-8-sig -> cp1251 (if Cyrillic letters present) -> latin-1
        content = None

        # 1. Try utf-8-sig (handles UTF-8 with BOM and standard UTF-8 without BOM)
        try:
            content = raw_bytes.decode("utf-8-sig")
            detected_encoding = "utf-8-sig"
        except UnicodeDecodeError:
            pass

        # 2. Try cp1251 (Windows Cyrillic) - only accept if decoded text contains Cyrillic letters
        if content is None:
            try:
                candidate = raw_bytes.decode("cp1251")
                # Cyrillic Unicode block: U+0400 - U+04FF, U+0500 - U+052F
                if any(('\u0400' <= ch <= '\u04ff') or ('\u0500' <= ch <= '\u052f') for ch in candidate):
                    content = candidate
                    detected_encoding = "cp1251"
            except (UnicodeDecodeError, LookupError):
                pass

        # 3. Fallback to latin-1
        if content is None:
            try:
                content = raw_bytes.decode("latin-1")
                detected_encoding = "latin-1"
            except UnicodeDecodeError:
                pass

        if content is None:
            return ParseResult(
                df=None,
                error="Unable to decode CSV with supported encodings (UTF-8-SIG, CP1251, Latin-1).",
                encoding=None,
                delimiter=actual_delim,
            )

        # Detect duplicate or blank headers via csv module before pandas silently renames them
        try:
            reader = csv.reader(io.StringIO(content), delimiter=actual_delim)
            raw_header = next(reader)
        except StopIteration:
            return ParseResult(
                df=None,
                error="CSV file contains no data or empty header row.",
                encoding=detected_encoding,
                delimiter=actual_delim,
            )
        except Exception as exc:
            return ParseResult(
                df=None,
                error=f"Failed to read CSV header row: {str(exc)}",
                encoding=detected_encoding,
                delimiter=actual_delim,
            )

        if not raw_header:
            return ParseResult(
                df=None,
                error="CSV file contains no data or empty header row.",
                encoding=detected_encoding,
                delimiter=actual_delim,
            )

        # Check for blank / empty column headers
        blank_indices = [
            i + 1 for i, col in enumerate(raw_header) if not col or col.strip() == ""
        ]
        if blank_indices:
            pos_str = ", ".join(f"column {p}" for p in blank_indices)
            return ParseResult(
                df=None,
                error=f"CSV header contains blank column name(s) at {pos_str}. Every column must have a non-empty name.",
                encoding=detected_encoding,
                delimiter=actual_delim,
            )

        # Check for duplicate column headers
        seen = set()
        duplicates = []
        for col in raw_header:
            col_clean = col.strip()
            if col_clean in seen and col_clean not in duplicates:
                duplicates.append(col_clean)
            seen.add(col_clean)

        if duplicates:
            dup_str = ", ".join(repr(c) for c in duplicates)
            return ParseResult(
                df=None,
                error=f"CSV header contains duplicate column name(s): {dup_str}. Duplicate column headers are not permitted.",
                encoding=detected_encoding,
                delimiter=actual_delim,
            )

        expected_cols = len(raw_header)

        def _ragged_row_error() -> Optional[ParseResult]:
            """Slow, exact scan for the first row with more fields than the header.
            Only run when the fast reader signals a problem, so clean files are read once."""
            for row_idx, row in enumerate(reader, start=2):
                if len(row) > expected_cols:
                    return ParseResult(
                        df=None,
                        error=f"Ragged row detected at line {row_idx}: expected {expected_cols} fields but found {len(row)} fields.",
                        encoding=detected_encoding,
                        delimiter=actual_delim,
                    )
            return None

        # Parse with strict string preservation to prevent stripping leading zeros
        # or coercing "NA" / "null" to NaN. The C reader rejects rows with too many
        # fields itself; the Python scan above only runs to word the error.
        try:
            df = pd.read_csv(
                io.StringIO(content),
                dtype=str,
                keep_default_na=False,
                delimiter=actual_delim,
                engine="c",
            )
        except pd.errors.ParserError:
            ragged = _ragged_row_error()
            if ragged is not None:
                return ragged
            raise

        # If EVERY data row has one extra field, pandas does not fail: it silently
        # uses the first column as the index. Treat that as a ragged file too.
        if not isinstance(df.index, pd.RangeIndex) or len(df.columns) != expected_cols:
            ragged = _ragged_row_error()
            if ragged is not None:
                return ragged

        return ParseResult(df=df, error=None, encoding=detected_encoding, delimiter=actual_delim)

    except pd.errors.EmptyDataError:
        return ParseResult(df=None, error="CSV file contains no data or empty header row.", encoding=detected_encoding, delimiter=actual_delim)
    except pd.errors.ParserError as pe:
        return ParseResult(df=None, error=f"Ragged row or CSV formatting error: {str(pe)}", encoding=detected_encoding, delimiter=actual_delim)
    except Exception as exc:
        return ParseResult(df=None, error=f"Failed to parse CSV file: {str(exc)}", encoding=detected_encoding, delimiter=actual_delim)
