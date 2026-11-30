"""Saved settings: file format, applying to a file, CLI --settings, and the app panel."""

import json

import numpy as np
import pandas as pd
import pytest

import datascope_cli
from core.settings import Settings, SettingsError
from core.version_checks import THRESHOLDS, VERSION, run_version_checks


def frame(n=300, seed=0, shift=0.0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "customer_id": [f"C{i + seed * 10000:06d}" for i in range(n)],
        "income": (rng.normal(50, 10, n) + shift).round(2).astype(str),
        "notes": [f"free text {i}" for i in range(n)],
        "plan": rng.choice(["a", "b", "c"], n),
        "churned": rng.choice(["0", "1"], n),
    }, dtype=object)


# --- format ---------------------------------------------------------------------
def test_round_trip():
    s = Settings({"target": "churned", "id": "customer_id", "time": None}, ["notes"], {"mean_shift_warn_sd": 1.0})
    again = Settings.from_json(s.to_json())
    assert again == s
    assert json.loads(s.to_json())["datascope_settings"] == 1


@pytest.mark.parametrize("payload, message", [
    ({"roles": {}}, "not a DATA-SCOPE settings file"),
    ({"datascope_settings": 2}, "not supported"),
    ({"datascope_settings": 1, "colour": "red"}, "Unknown setting"),
    ({"datascope_settings": 1, "roles": {"label": "y"}}, "Unknown role"),
    ({"datascope_settings": 1, "thresholds": {"nope": 1}}, "Unknown threshold"),
    ({"datascope_settings": 1, "thresholds": {"min_z": -1}}, "0 or more"),
    ({"datascope_settings": 1, "thresholds": {"min_z": True}}, "0 or more"),
    ({"datascope_settings": 1, "thresholds": {"missing_shift_warn_pp": 30, "missing_shift_block_pp": 10}}, "at least"),
    ({"datascope_settings": 1, "ignore_columns": "notes"}, "list"),
])
def test_invalid_files_are_rejected_with_a_reason(payload, message):
    with pytest.raises(SettingsError, match=message):
        Settings.from_dict(payload)


def test_not_json():
    with pytest.raises(SettingsError, match="not valid JSON"):
        Settings.from_json(b"{oops")


def test_apply_skips_what_the_file_lacks():
    s = Settings({"target": "churned", "id": "missing_col", "time": "notes"}, ["notes", "gone"], {})
    roles, ignore, notes = s.apply(frame().columns)
    assert roles == {"target": "churned", "id": None, "time": None, "group": None}
    assert ignore == ("notes",)
    assert any("missing_col" in n for n in notes)
    assert any("gone" in n for n in notes)
    assert any("ignore list" in n for n in notes)


# --- effect on checks ---------------------------------------------------------------
def test_threshold_override_changes_the_finding():
    b, a = frame(seed=0), frame(seed=1, shift=6.0)       # mean moves ~0.6 std devs
    default = run_version_checks(b, a, VERSION, {"id": "customer_id"})
    assert "numeric_shift" in {i.check for i in default.issues}
    relaxed = run_version_checks(b, a, VERSION, {"id": "customer_id"}, thresholds={"mean_shift_warn_sd": 1.0})
    assert "numeric_shift" not in {i.check for i in relaxed.issues}
    assert "1 standard deviations" in " ".join(relaxed.passed)


def test_ignored_column_is_not_checked_and_inputs_untouched():
    b, a = frame(seed=0), frame(seed=1)
    a["plan"] = "z"                                          # every category new
    b0, a0 = b.copy(), a.copy()
    r = run_version_checks(b, a, VERSION, {}, ignore_columns=("plan",))
    assert not any("plan" in i.columns for i in r.issues)
    pd.testing.assert_frame_equal(a, a0)
    pd.testing.assert_frame_equal(b, b0)


def test_unknown_threshold_name_raises():
    with pytest.raises(ValueError, match="Unknown threshold"):
        run_version_checks(frame(), frame(), VERSION, {}, thresholds={"typo": 1})


# --- CLI ----------------------------------------------------------------------------
def test_cli_uses_settings_file(tmp_path, capsys):
    b, a = frame(seed=0), frame(seed=1, shift=6.0)
    pb, pa = tmp_path / "b.csv", tmp_path / "a.csv"
    b.to_csv(pb, index=False)
    a.to_csv(pa, index=False)
    settings = tmp_path / "datascope_settings.json"
    settings.write_bytes(Settings({"target": "churned", "id": "customer_id", "time": None}, ["notes"],
                                  {"mean_shift_warn_sd": 1.0}).to_json())
    assert datascope_cli.main(["compare", str(pb), str(pa), "--no-guess"]) == 1          # shift warns
    capsys.readouterr()
    code = datascope_cli.main(["compare", str(pb), str(pa), "--settings", str(settings), "--out", str(tmp_path)])
    assert code == 0
    out = capsys.readouterr().out
    assert "target=churned" in out and "id=customer_id" in out
    record = json.loads(next(tmp_path.glob("*_readiness.json")).read_text(encoding="utf-8"))
    assert record["ignored_columns"] == ["notes"]
    assert record["thresholds"]["mean_shift_warn_sd"] == 1.0


def test_cli_flag_beats_settings(tmp_path, capsys):
    p = tmp_path / "d.csv"
    frame().to_csv(p, index=False)
    s = tmp_path / "s.json"
    s.write_bytes(Settings({"target": "plan", "id": None, "time": None}, [], {}).to_json())
    datascope_cli.main(["check", str(p), "--settings", str(s), "--target", "churned"])
    assert "target=churned" in capsys.readouterr().out


def test_cli_bad_settings_file_exits_3(tmp_path, capsys):
    p = tmp_path / "d.csv"
    frame().to_csv(p, index=False)
    s = tmp_path / "s.json"
    s.write_text('{"datascope_settings": 1, "colour": 1}')
    assert datascope_cli.main(["check", str(p), "--settings", str(s)]) == 3
    assert "Unknown setting" in capsys.readouterr().err


# --- app ----------------------------------------------------------------------------
def test_app_loads_settings_into_role_pickers_and_ignore_list():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("customers.csv", frame().to_csv(index=False).encode())
    at.run()
    assert not at.exception
    settings_up = [u for u in at.file_uploader if u.key and u.key.startswith("settings_upload_check_")][0]
    settings_up.upload("datascope_settings.json",
                       Settings({"target": "plan", "id": "customer_id", "time": None}, ["notes"], {}).to_json())
    at.run()
    assert not at.exception
    assert not [w for w in at.warning if "default value" in str(w.value)]
    target = [s for s in at.selectbox if s.key and s.key.startswith("role_target_")][0]
    ignore = [m for m in at.multiselect if m.key and m.key.startswith("settings_ignore_check_")][0]
    assert target.value == "plan"
    assert ignore.value == ["notes"]
    assert any("Loaded datascope_settings.json" in s.value for s in at.success)
    labels = [b.label for b in at.download_button]
    assert "Save settings (.json)" in labels
