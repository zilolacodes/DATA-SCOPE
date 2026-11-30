"""Python API: datascope.check / compare / split on paths and DataFrames."""

import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import datascope


def frame(n=400, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(n)],
        "age": rng.integers(18, 70, n),                       # typed: the API converts to text
        "income": rng.normal(50000, 8000, n).round(2),
        "plan": rng.choice(["basic", "plus", "pro"], n),
        "churned": rng.choice([0, 1], n, p=[0.7, 0.3]),
    })


def test_check_dataframe_and_path_agree(tmp_path):
    df = frame()
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    a, b = datascope.check(df, target="churned"), datascope.check(p, target="churned")
    assert a.verdict == b.verdict == datascope.READY
    assert [i.check for i in a.issues] == [i.check for i in b.issues]
    assert a.roles["id"] == "customer_id"                     # guessed
    assert a.ok and a.signal and a.signal[0]["column"] in df.columns


def test_dataframe_is_not_modified():
    df = frame()
    before = df.copy(deep=True)
    datascope.check(df, target="churned")
    datascope.split(df.iloc[:300], df.iloc[300:], target="churned")
    pd.testing.assert_frame_equal(df, before)


def test_raise_if_not_ready():
    df = frame().astype(str)
    df.loc[:4, "churned"] = ""
    r = datascope.check(df, target="churned")
    assert r.verdict == datascope.NOT_READY and not r.ok
    with pytest.raises(datascope.DataNotReady, match="no value in the target"):
        r.raise_if_not_ready()
    warn = datascope.check(pd.concat([frame(), frame().iloc[:3]]), target="churned", id=None, guess=False)
    assert warn.verdict == datascope.READY_WITH_WARNINGS
    warn.raise_if_not_ready()                                  # warnings allowed by default
    with pytest.raises(datascope.DataNotReady):
        warn.raise_if_not_ready(allow_warnings=False)


def test_split_with_validation_and_group():
    df = frame(600).assign(household=[f"H{i // 3}" for i in range(600)])
    r = datascope.split(df.iloc[:401], df.iloc[500:], validation=df.iloc[401:500],
                        target="churned", id="customer_id", group="household")
    assert r.kind == "train/validation/test split"
    checks = {i.check for i in r.issues}
    assert "split_group_overlap" in checks and r.verdict == datascope.NOT_READY
    assert set(r.issues_frame()["file"]) <= {"test", "validation"}


def test_compare_and_reports(tmp_path):
    old, new = frame(), frame(seed=1).drop(columns=["income"])
    r = datascope.compare(old, new, id="customer_id")
    assert r.verdict == datascope.NOT_READY and "columns_removed" in {i.check for i in r.issues}
    r.save_report(tmp_path / "r.json")
    r.save_report(tmp_path / "r.html")
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["kind"] == "new version"
    with pytest.raises(ValueError):
        r.save_report(tmp_path / "r.txt")
    with pytest.raises(ValueError):
        r.fix_script()


def test_fix_script_from_api(tmp_path):
    p = tmp_path / "d.csv"
    d = frame().astype(str)
    d.loc[:9, "plan"] = "   "
    d.to_csv(p, index=False)
    r = datascope.check(p, target="churned")
    path = r.save_fix_script(tmp_path / "fix.py")
    out = subprocess.run([sys.executable, path.name], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert (tmp_path / "d_fixed.csv").exists()


def test_reprs_and_bad_role():
    r = datascope.check(frame(), target="churned")
    assert repr(r).startswith("<DATA-SCOPE check: Ready")
    assert "Ready" in r._repr_html_()
    with pytest.raises(KeyError, match="nope"):
        datascope.check(frame(), target="nope")
    with pytest.raises(FileNotFoundError):
        datascope.check("does_not_exist.csv")


def test_read_returns_text(tmp_path):
    p = tmp_path / "ids.csv"
    p.write_text("id,v\n001,1.50\n002,NA\n", encoding="utf-8")
    df = datascope.read(p)
    assert df["id"].tolist() == ["001", "002"] and df["v"].tolist() == ["1.50", "NA"]
