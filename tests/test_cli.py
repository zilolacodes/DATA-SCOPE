"""Tests for datascope_cli.py: verdicts, exit codes and report files."""

import json
from pathlib import Path

import datascope_cli

ROOT = Path(__file__).resolve().parent.parent


def _csv(path: Path, text: str) -> str:
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_check_ready_exits_0(tmp_path, capsys):
    f = _csv(tmp_path / "ok.csv", "id,x,label\n" + "".join(f"{i},{i * 1.5},{i % 2}\n" for i in range(30)))
    assert datascope_cli.main(["check", f]) == 0
    assert "READY" in capsys.readouterr().out


def test_check_blocking_exits_2_and_writes_reports(tmp_path):
    f = _csv(tmp_path / "bad.csv", "id,x,label\n1,a,0\n1,b,1\n2,c,\n")
    assert datascope_cli.main(["check", f, "--id", "id", "--target", "label", "--out", str(tmp_path / "r")]) == 2
    record = json.loads((tmp_path / "r" / "bad_readiness.json").read_text(encoding="utf-8"))
    assert record["verdict"] == "Not ready" and len(record["file"]["sha256"]) == 64
    assert (tmp_path / "r" / "bad_readiness.html").exists()


def test_warnings_exit_1_unless_allowed(tmp_path):
    f = _csv(tmp_path / "w.csv", "a,b\n1,x\n1,x\n2,y\n")          # duplicate row → warning
    assert datascope_cli.main(["check", f, "--no-guess"]) == 1
    assert datascope_cli.main(["check", f, "--no-guess", "--allow-warnings"]) == 0


def test_compare_version_and_split(tmp_path):
    b, a = str(ROOT / "M3C4_BEFORE.csv"), str(ROOT / "M3C4_AFTER.csv")
    assert datascope_cli.main(["compare", b, a, "--id", "row_id", "--quiet"]) == 2      # column removed
    assert datascope_cli.main(["compare", b, a, "--split", "--id", "row_id", "--out", str(tmp_path)]) == 2
    record = json.loads(next(tmp_path.glob("*_readiness.json")).read_text(encoding="utf-8"))
    assert record["kind"] == "train/test split"
    assert [f["role"] for f in record["files"]] == ["training set", "test set"]
    assert "split_overlap" in {i["check"] for i in record["issues"]}


def test_input_errors_exit_3(tmp_path, capsys):
    assert datascope_cli.main(["check", str(tmp_path / "missing.csv")]) == 3
    f = _csv(tmp_path / "x.csv", "a\n1\n")
    assert datascope_cli.main(["check", f, "--target", "nope"]) == 3
    assert "not in the file" in capsys.readouterr().err
