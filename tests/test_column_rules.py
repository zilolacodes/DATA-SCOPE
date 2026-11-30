"""Column rules: team-defined checks without code, in the app, settings, CLI and API."""

import json

import pandas as pd
import pytest

import datascope
import datascope_cli
from core.checks import BLOCKING, NOT_READY, READY, READY_WITH_WARNINGS, WARNING, run_checks
from core.column_rules import RuleError, apply_rules, run_column_rules, validate
from core.settings import Settings, SettingsError


def data():
    return pd.DataFrame({
        "order_id": ["1", "2", "2", "", "5", "6"],
        "age": ["25", "130", "", "abc", "-1", "40"],
        "country": ["UZ", "KZ", "uz", "FR", "", "UZ"],
        "email": ["a@b.c", "bad", "x@y.z", "", "q@w.e", "e@f.g"],
    })


def one(rule, df=None):
    issues, passed = run_column_rules(df if df is not None else data(), [rule])
    return issues, passed


def test_range_flags_out_of_range_and_non_numbers_but_not_empty():
    (i,), _ = one({"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"})
    assert i.severity == BLOCKING and i.rows == [1, 3, 4]
    assert i.title == '3 rows break the rule: "age" must be between 0 and 120'


@pytest.mark.parametrize("value, rows", [("..100", [1, 3]), ("0..", [3, 4]), ("0,5..200", [3, 4])])
def test_open_ranges_and_decimal_comma(value, rows):
    (i,), _ = one({"column": "age", "rule": "range", "value": value, "severity": "warning"})
    assert i.rows == rows


def test_allowed_pattern_not_empty_unique():
    (i,), _ = one({"column": "country", "rule": "allowed", "value": "UZ, KZ", "severity": "warning"})
    assert i.rows == [2, 3] and i.severity == WARNING
    (i,), _ = one({"column": "email", "rule": "pattern", "value": r"[^@\s]+@[^@\s]+\.\w+", "severity": "warning"})
    assert i.rows == [1]
    (i,), _ = one({"column": "order_id", "rule": "not_empty", "value": "", "severity": "blocking"})
    assert i.rows == [3] and i.title.startswith("1 row breaks")
    (i,), _ = one({"column": "order_id", "rule": "unique", "value": "", "severity": "blocking"})
    assert i.rows == [1, 2]


def test_passing_rule_is_listed_as_passed():
    issues, passed = one({"column": "age", "rule": "range", "value": "-10..1000", "severity": "warning"},
                         data().assign(age=["1", "2", "3", "4", "5", "6"]))
    assert not issues and passed == ['Rule: "age" must be between -10 and 1000']


def test_missing_column_is_a_warning_not_a_crash():
    (i,), _ = one({"column": "nope", "rule": "unique", "value": "", "severity": "blocking"})
    assert i.check == "rule_missing_column" and i.severity == WARNING


@pytest.mark.parametrize("rule, message", [
    ({"column": "a", "rule": "between", "value": "", "severity": "warning"}, "rule must be one of"),
    ({"column": "a", "rule": "range", "value": "120", "severity": "warning"}, "min..max"),
    ({"column": "a", "rule": "range", "value": "9..1", "severity": "warning"}, "larger than max"),
    ({"column": "a", "rule": "pattern", "value": "([", "severity": "warning"}, "not a valid regular expression"),
    ({"column": "a", "rule": "allowed", "value": " , ", "severity": "warning"}, "list the allowed values"),
    ({"column": "a", "rule": "unique", "value": "", "severity": "fatal"}, "blocking or warning"),
    ({"column": "", "rule": "unique", "value": "", "severity": "warning"}, "column is missing"),
])
def test_invalid_rules_explain_themselves(rule, message):
    with pytest.raises(RuleError, match=message):
        validate([rule])


def test_rules_change_the_verdict_and_input_is_untouched():
    df = pd.DataFrame({"id": [str(i) for i in range(30)], "x": [str(i * 1.5) for i in range(30)],
                       "y": [str(i % 2) for i in range(30)]})
    before = df.copy()
    base = run_checks(df, {"target": "y", "id": "id"})
    assert base.verdict == READY
    warn = apply_rules(base, df, [{"column": "x", "rule": "range", "value": "0..10", "severity": "warning"}])
    assert warn.verdict == READY_WITH_WARNINGS
    block = apply_rules(base, df, [{"column": "x", "rule": "range", "value": "0..10", "severity": "blocking"}])
    assert block.verdict == NOT_READY and block.issues[0].check == "column_rule"
    pd.testing.assert_frame_equal(df, before)


def test_settings_round_trip_and_validation():
    rules = [{"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"}]
    s = Settings({"target": None}, [], {}, rules)
    assert Settings.from_json(s.to_json()).column_rules == rules
    with pytest.raises(SettingsError, match="rule must be one of"):
        Settings.from_dict({"datascope_settings": 1, "column_rules": [{"column": "a", "rule": "x"}]})


def test_cli_applies_rules_from_settings(tmp_path, capsys):
    p = tmp_path / "d.csv"
    data().to_csv(p, index=False)
    s = tmp_path / "s.json"
    s.write_bytes(Settings({}, [], {}, [{"column": "age", "rule": "range", "value": "0..120",
                                          "severity": "blocking"}]).to_json())
    code = datascope_cli.main(["check", str(p), "--settings", str(s), "--no-guess", "--out", str(tmp_path)])
    assert code == 2
    assert 'must be between 0 and 120' in capsys.readouterr().out
    record = json.loads((tmp_path / "d_readiness.json").read_text(encoding="utf-8"))
    assert record["column_rules"][0]["column"] == "age"
    assert "Column rules" in (tmp_path / "d_readiness.html").read_text(encoding="utf-8")
    assert "break the rule" in (tmp_path / "d_fix.py").read_text(encoding="utf-8")


def test_api_rules():
    r = datascope.check(data(), guess=False,
                        rules=[{"column": "country", "rule": "allowed", "value": "UZ, KZ", "severity": "blocking"}])
    assert r.verdict == datascope.NOT_READY
    with pytest.raises(RuleError):
        datascope.check(data(), rules=[{"column": "a", "rule": "nope"}])


def test_app_rules_table_and_loading_from_settings():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("d.csv", data().to_csv(index=False).encode())
    at.run()
    up = [u for u in at.file_uploader if u.key and u.key.startswith("settings_upload_check_")][0]
    up.upload("datascope_settings.json", Settings({}, [], {}, [
        {"column": "age", "rule": "range", "value": "0..120", "severity": "blocking"}]).to_json())
    at.run()
    assert not at.exception
    assert any("must be between 0 and 120" in e.label for e in at.expander)
    assert any(e.label.startswith("Settings") and "1 rule" in e.label for e in at.expander)
