"""
Pytest configuration and shared fixtures for Data-Scope.
Provides reusable sample CSV files, temporary path builders,
and access to M3C4 reliability test datasets.
"""

from pathlib import Path
import pytest
from core.parsing import MAX_FILE_SIZE_BYTES


WORKSPACE_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture
def workspace_path() -> Path:
    """Return the root workspace path."""
    return WORKSPACE_DIR


@pytest.fixture
def m3c4_files() -> dict:
    """Return paths to M3C4 reference CSV files if present in the workspace."""
    filenames = [
        "M3C4_BEFORE.csv",
        "M3C4_AFTER.csv",
        "M3C4_REORDERED_BEFORE.csv",
        "M3C4_DUPLICATE_ID.csv",
        "M3C4_TEXT_IDS.csv",
    ]
    files = {}
    for fname in filenames:
        p = WORKSPACE_DIR / fname
        if p.exists():
            files[fname] = p
    return files


@pytest.fixture
def m3c4_before_bytes(m3c4_files) -> bytes:
    """Bytes content of M3C4_BEFORE.csv."""
    p = m3c4_files.get("M3C4_BEFORE.csv")
    if p and p.exists():
        return p.read_bytes()
    # Fallback synthetic dataset
    return (
        "row_id,customer_name,country,order_val,status,notes\n"
        "1001,Alpha Corp,US,500,Active,\n"
        "1002,Beta LLC,UK,250,Pending,   \n"
        "1003,Gamma Inc,DE,750,Active,Priority\n"
        "1004,Delta AG,CH,,Active,Standard\n"
        "1005,Epsilon,FR,120,Inactive,\n"
        "1006,Zeta Ltd,JP,900,Active,Express\n"
    ).encode("utf-8")


@pytest.fixture
def m3c4_after_bytes(m3c4_files) -> bytes:
    """Bytes content of M3C4_AFTER.csv."""
    p = m3c4_files.get("M3C4_AFTER.csv")
    if p and p.exists():
        return p.read_bytes()
    return (
        "row_id,customer_name,country,order_val,status,notes\n"
        "1001,Alpha Corp,US,550,Active,Updated\n"
        "1002,Beta LLC,UK,250,Pending,   \n"
        "1003,Gamma Inc,DE,750,Active,Priority\n"
        "1004,Delta AG,CH,300,Active,Standard\n"
        "1005,Epsilon,FR,120,Inactive,\n"
        "1007,Theta GmbH,AT,450,Active,New\n"
    ).encode("utf-8")


@pytest.fixture
def csv_factory(tmp_path):
    """Factory fixture to create sample CSV files on disk or in bytes."""
    def _create_csv(filename: str, content: str | bytes, encoding: str = "utf-8") -> Path:
        filepath = tmp_path / filename
        if isinstance(content, str):
            filepath.write_text(content, encoding=encoding)
        else:
            filepath.write_bytes(content)
        return filepath
    return _create_csv


@pytest.fixture
def exactly_5mb_csv_bytes() -> bytes:
    """Generate valid CSV bytes of exactly 5,242,880 bytes (MAX_FILE_SIZE_BYTES)."""
    header = b"colA,colB\n"
    # Row template is 4 bytes: b"1,2\n"
    total_target = 5_242_880  # boundary tests patch the limit to this size
    remaining = total_target - len(header)
    row = b"1,2\n"
    full_rows = remaining // len(row)
    rem_bytes = remaining % len(row)

    # Build exact byte sequence
    content = bytearray(header)
    content.extend(row * full_rows)
    if rem_bytes > 0:
        # e.g., if rem_bytes is 1, replace last char with padded newline or comment
        content.extend(b"\n" * rem_bytes)
    assert len(content) == 5_242_880
    return bytes(content)


@pytest.fixture
def oversized_5mb_csv_bytes(exactly_5mb_csv_bytes) -> bytes:
    """Generate valid CSV bytes of exactly 5,242,881 bytes (exceeds limit by 1 byte)."""
    content = bytearray(exactly_5mb_csv_bytes)
    content.extend(b"\n")
    assert len(content) == 5_242_881
    return bytes(content)
