"""The fix script: valid Python, fixes what it claims, never touches the original file."""

import hashlib
import io
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import datascope_cli
from core.checks import run_checks
from core.fix_script import build_fix_script, fix_count
from core.parsing import parse_csv_file

ROLES = {"target": "label", "id": "id", "time": None}
AUTO = {"space_only", "placeholders", "category_variants", "empty_columns", "constant_columns",
        "duplicate_rows", "target_missing", "id_missing"}


def messy(n=200, seed=1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({
        "id": [f"{i:04d}" for i in range(n)],
        "age": rng.integers(18, 70, n).astype(str),
        "city": rng.choice(["Paris", "paris ", "Lyon"], n),
        "note": ["   " if i % 17 == 0 else "x" * (i % 3 + 1) for i in range(n)],
        "const": "A",
        "empty": "",
        "weight": ["-999" if i % 25 == 0 else str(60 + i % 30) for i in range(n)],
        "label": rng.choice(["0", "1"], n),
    })
    d.loc[3, "label"] = ""
    d.loc[5, "age"] = "N/A"
    return pd.concat([d, d.iloc[[10, 11]]], ignore_index=True)


def _run(tmp_path, data_name: str, raw: bytes):
    src = tmp_path / data_name
    src.write_bytes(raw)
    res = parse_csv_file(raw, filename=data_name)
    result = run_checks(res.df, ROLES)
    script = build_fix_script(result, data_name, res.delimiter, res.encoding,
                              hashlib.sha256(raw).hexdigest(), "test")
    (tmp_path / "fix.py").write_text(script, encoding="utf-8")
    proc = subprocess.run([sys.executable, "fix.py"], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return result, script, src


def test_script_fixes_automatic_findings_and_keeps_original(tmp_path):
    raw = messy().to_csv(index=False).encode()
    before, script, src = _run(tmp_path, "data.csv", raw)
    assert src.read_bytes() == raw                                       # original untouched
    fixed = parse_csv_file((tmp_path / "data_fixed.csv").read_bytes()).df
    after = run_checks(fixed, ROLES)
    assert {i.check for i in before.issues} & AUTO                       # there was something to fix
    assert not ({i.check for i in after.issues} & AUTO), [i.check for i in after.issues]
    assert "empty" not in fixed.columns and "const" not in fixed.columns
    assert fixed["id"].str.len().eq(4).all()                             # leading zeros survive the round trip
    assert set(fixed["city"]) <= {"paris", "lyon"}


def test_judgement_calls_stay_commented_out():
    df = messy()
    df["leak"] = df["label"].map({"0": "rejected", "1": "approved", "": ""})
    result = run_checks(df, ROLES)
    script = build_fix_script(result, "data.csv", ",", "utf-8-sig")
    assert "target_leakage" in {i.check for i in result.issues}
    active = [l for l in script.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    assert not any("'leak'" in l for l in active)                        # never dropped automatically
    assert any("# df = df.drop(columns=['leak'])" in l for l in script.splitlines())


def test_parquet_source_writes_parquet(tmp_path):
    buf = io.BytesIO()
    messy().to_parquet(buf)
    _, script, src = _run(tmp_path, "data.parquet", buf.getvalue())
    assert "read_parquet" in script
    assert (tmp_path / "data_fixed.parquet").exists()


def test_clean_file_has_no_fixes():
    clean = pd.DataFrame({"id": [f"{i}" for i in range(50)], "x": [str(i * 1.5) for i in range(50)],
                          "label": [str(i % 2) for i in range(50)]})
    result = run_checks(clean, ROLES)
    assert fix_count(result) == 0
    script = build_fix_script(result, "c.csv", ",", "utf-8-sig")
    compile(script, "fix.py", "exec")
    assert "No automatic fixes" in script


def test_script_is_valid_python_for_every_check_combination():
    result = run_checks(messy(), ROLES)
    compile(build_fix_script(result, "data.csv", ";", "cp1251", ignored=["note"]), "fix.py", "exec")


def test_cli_writes_fix_script(tmp_path):
    p = tmp_path / "data.csv"
    messy().to_csv(p, index=False)
    datascope_cli.main(["check", str(p), "--target", "label", "--id", "id", "--out", str(tmp_path / "out")])
    assert (tmp_path / "out" / "data_fix.py").exists()


def test_app_offers_fix_script_download():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("data.csv", messy().to_csv(index=False).encode())
    at.run()
    assert not at.exception
    labels = [b.label for b in at.download_button]
    assert any(l.startswith("Download fix script (") for l in labels), labels
