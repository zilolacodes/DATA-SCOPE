"""Python custom checks: loaded from a folder, isolated, failures reported, used everywhere."""

import pandas as pd
import pytest

import datascope
import datascope_cli
from core.checks import BLOCKING, NOT_READY, WARNING, run_checks
from core.plugins import apply_custom_checks, finding, fingerprint, load_checks, run_custom_checks

GOOD = '''
import pandas as pd
from core.plugins import finding
TITLE = "Totals add up"
def check(df, roles):
    total = pd.to_numeric(df["total"], errors="coerce")
    parts = pd.to_numeric(df["subtotal"], errors="coerce") + pd.to_numeric(df["tax"], errors="coerce")
    bad = (total - parts).abs() > 0.01
    return [finding("Totals do not add up", rows=bad, severity="blocking", columns=["total"])] if bad.any() else []
'''


@pytest.fixture
def folder(tmp_path, monkeypatch):
    d = tmp_path / "custom_checks"
    d.mkdir()
    monkeypatch.setenv("DATASCOPE_CHECKS_DIR", str(d))
    return d


def orders(bad_rows=(1, 3)):
    df = pd.DataFrame({"order": [str(i) for i in range(6)], "subtotal": ["10"] * 6, "tax": ["2"] * 6,
                       "total": ["12"] * 6})
    for r in bad_rows:
        df.loc[r, "total"] = "13"
    return df


def test_no_folder_means_nothing_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("DATASCOPE_CHECKS_DIR", str(tmp_path / "absent"))
    assert load_checks() == [] and fingerprint() == ""
    base = run_checks(orders(), {})
    assert apply_custom_checks(base, orders()) is base


def test_good_check_adds_a_finding_and_changes_the_verdict(folder):
    (folder / "totals.py").write_text(GOOD)
    df = orders()
    result = apply_custom_checks(run_checks(df, {}), df)
    i = [x for x in result.issues if x.check == "custom_check"][0]
    assert i.severity == BLOCKING and i.rows == [1, 3] and i.count == 2 and i.source == "totals.py"
    assert result.verdict == NOT_READY
    ok = apply_custom_checks(run_checks(orders(()), {}), orders(()))
    assert "Custom check: Totals add up" in ok.passed


def test_broken_files_become_warnings_not_crashes(folder):
    (folder / "syntax.py").write_text("def check(df, roles):\n    return [\n")
    (folder / "raises.py").write_text("def check(df, roles):\n    raise KeyError('total_amount')\n")
    (folder / "no_func.py").write_text("x = 1\n")
    (folder / "wrong_type.py").write_text("def check(df, roles):\n    return ['oops']\n")
    issues, _, names = run_custom_checks(orders(), {})
    assert sorted(names) == ["no_func.py", "raises.py", "syntax.py", "wrong_type.py"]
    assert {i.check for i in issues} == {"custom_check_error"}
    assert all(i.severity == WARNING for i in issues)
    assert any("KeyError" in i.why and "line 2" in i.why for i in issues)


def test_underscore_files_are_skipped_and_checks_cannot_modify_data(folder):
    (folder / "_draft.py").write_text("def check(df, roles):\n    raise RuntimeError\n")
    (folder / "vandal.py").write_text("def check(df, roles):\n    df['total'] = 'x'\n    return []\n")
    df = orders()
    before = df.copy()
    issues, passed, names = run_custom_checks(df, {})
    assert names == ["vandal.py"] and not issues
    pd.testing.assert_frame_equal(df, before)


def test_fingerprint_changes_when_a_check_changes(folder):
    (folder / "totals.py").write_text(GOOD)
    a = fingerprint()
    (folder / "totals.py").write_text(GOOD + "\n# edited\n")
    assert fingerprint() != a


def test_finding_helper():
    f = finding("x", rows=[5, 7], severity="note")
    assert f.count == 2 and f.rows == [5, 7]
    with pytest.raises(ValueError):
        finding("x", severity="fatal")


def test_cli_and_api_use_custom_checks(folder, tmp_path, capsys):
    (folder / "totals.py").write_text(GOOD)
    p = tmp_path / "orders.csv"
    orders().to_csv(p, index=False)
    assert datascope_cli.main(["check", str(p), "--no-guess"]) == 2
    assert "Totals do not add up" in capsys.readouterr().out
    assert datascope.check(p, guess=False).verdict == datascope.NOT_READY


def test_shipped_example_is_valid_and_disabled():
    from pathlib import Path
    from core.plugins import load_checks
    example = Path(__file__).resolve().parent.parent / "custom_checks"
    assert (example / "_example_check.py").exists()
    assert load_checks(example) == []           # underscore: off until renamed
    # the example itself works when enabled
    import importlib.util
    spec = importlib.util.spec_from_file_location("ex", example / "_example_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    df = pd.DataFrame({"signup_date": ["2024-05-01", "2024-01-01"], "last_active": ["2024-03-01", "2024-02-01"]})
    (f,) = mod.check(df, {})
    assert f.rows == [0]


def test_app_lists_custom_checks(folder):
    (folder / "totals.py").write_text(GOOD)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("orders.csv", orders().to_csv(index=False).encode())
    at.run()
    assert not at.exception
    assert any("Custom checks from custom_checks/: totals.py" in c.value for c in at.caption)
    assert any("Totals do not add up" in e.label for e in at.expander)
