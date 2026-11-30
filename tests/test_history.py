"""Check history: explicit saving, no data values stored, diff between exports."""

import json

import pandas as pd
import pytest

import datascope
import datascope_cli
from core import history
from core.checks import run_checks


@pytest.fixture(autouse=True)
def isolated_history(tmp_path, monkeypatch):
    monkeypatch.setenv("DATASCOPE_HISTORY_DIR", str(tmp_path / "hist"))
    return tmp_path / "hist"


def export(n=60, extra_dupes=0, blank_labels=0):
    df = pd.DataFrame({"id": [f"{i:03d}" for i in range(n)], "x": [str(i * 1.5) for i in range(n)],
                       "secret_value": [f"s{i}" for i in range(n)], "y": [str(i % 2) for i in range(n)]})
    if extra_dupes:
        df = pd.concat([df, df.iloc[:extra_dupes]], ignore_index=True)
    if blank_labels:
        df.loc[30: 30 + blank_labels - 1, "y"] = ""
    return df


def entry(df, name="customers.csv", sha="a" * 64):
    return history.make_entry(run_checks(df, {"target": "y", "id": None}), name, sha, 100)


def test_nothing_saved_until_asked(isolated_history):
    datascope.check(export(), target="y")
    assert not isolated_history.exists()


def test_save_load_and_no_data_values(isolated_history):
    path = history.save(entry(export(extra_dupes=2)))
    text = path.read_text(encoding="utf-8")
    assert "secret_value" not in text and "s1" not in text        # column names of findings only, no values
    assert history.load("customers.csv")[0]["verdict"] == "Ready with warnings"


def test_same_content_replaces_not_duplicates():
    history.save(entry(export()))
    history.save(entry(export()))
    history.save(entry(export(), sha="b" * 64))
    assert len(history.load("customers.csv")) == 2


def test_diff_new_resolved_changed():
    old = entry(export(extra_dupes=2))
    new = entry(export(extra_dupes=5, blank_labels=3), sha="b" * 64)
    d = history.diff(old, new)
    assert [f["check"] for f in d["new"]] == ["target_missing"]
    assert d["changed"][0]["check"] == "duplicate_rows" and d["changed"][0]["after"] == 5
    assert history.diff(new, old)["resolved"][0]["check"] == "target_missing"


def test_dataset_key_and_corrupt_lines(isolated_history):
    assert history.dataset_key("my data (v2).csv") == "my_data_v2"
    history.save(entry(export()))
    p = isolated_history / "customers.jsonl"
    p.write_text(p.read_text() + "{broken\n", encoding="utf-8")
    assert len(history.load("customers.csv")) == 1


def test_api_save_to_history(tmp_path):
    p = tmp_path / "customers.csv"
    export().to_csv(p, index=False)
    r = datascope.check(p, target="y")
    r.save_to_history()
    assert len(r.history()) == 1
    with pytest.raises(ValueError):
        datascope.compare(export(), export()).save_to_history()


def test_cli_history_reports_changes(tmp_path, capsys):
    p = tmp_path / "customers.csv"
    export(extra_dupes=2).to_csv(p, index=False)
    datascope_cli.main(["check", str(p), "--target", "y", "--history"])
    export(extra_dupes=2, blank_labels=4).to_csv(p, index=False)
    datascope_cli.main(["check", str(p), "--target", "y", "--history"])
    out = capsys.readouterr().out
    assert "1 new" in out and "NEW" in out and "no value in the target" in out


def test_app_save_button_and_comparison(tmp_path):
    from streamlit.testing.v1 import AppTest
    history.save(entry(export(extra_dupes=2), sha="0" * 64))       # an earlier export
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("customers.csv", export(blank_labels=3).to_csv(index=False).encode())
    at.run()
    t = [s for s in at.selectbox if s.key and s.key.startswith("role_target_")][0]
    t.set_value("y").run()
    assert any(e.label.startswith('History of "customers" (1 saved run)') for e in at.expander)
    md = " ".join(m.value for m in at.markdown)
    assert "Compared with the previous export" in md and "**New**" in md and "**Resolved**" in md
    [b for b in at.button if b.key and b.key.startswith("history_save_")][0].click().run()
    assert not at.exception
    assert len(history.load("customers.csv")) == 2
