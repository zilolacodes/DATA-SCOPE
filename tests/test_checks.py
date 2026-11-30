"""Readiness checks: each planted problem is found, clean data passes, and nothing is mutated."""
import numpy as np
import pandas as pd
import pytest

from core.checks import (
    infer_roles, run_checks, BLOCKING, WARNING, READY, READY_WITH_WARNINGS, NOT_READY,
)


def _clean(n=400, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(n)],
        "signup_date": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "age": rng.integers(18, 80, n).astype(str),
        "plan": rng.choice(["Basic", "Pro", "Team"], n),
        "income": rng.normal(5e4, 1e4, n).round(2).astype(str),
        "churned": rng.choice(["0", "1"], n, p=[0.7, 0.3]),
    })


def _checks(df, roles=None):
    res = run_checks(df, roles if roles is not None else infer_roles(df))
    return res, {i.check: i for i in res.issues}


def test_roles_are_inferred():
    assert infer_roles(_clean()) == {"target": "churned", "id": "customer_id", "time": "signup_date"}


def test_clean_dataset_is_ready():
    res, found = _checks(_clean())
    assert res.verdict == READY, [i.title for i in res.issues]
    assert res.passed


def test_input_is_not_modified():
    df = _clean()
    before = df.copy(deep=True)
    df.loc[0, "plan"] = " Basic"
    before.loc[0, "plan"] = " Basic"
    run_checks(df, infer_roles(df))
    pd.testing.assert_frame_equal(df, before)


def test_missing_target_blocks():
    df = _clean(); df.loc[:4, "churned"] = ""
    res, found = _checks(df)
    assert res.verdict == NOT_READY and found["target_missing"].count == 5
    assert found["target_missing"].rows[:5] == [0, 1, 2, 3, 4]


def test_perfect_predictor_is_flagged_as_leakage():
    df = _clean(); df["refund_issued"] = np.where(df.churned == "1", "yes", "no")
    res, found = _checks(df)
    assert found["target_leakage"].severity == BLOCKING
    assert found["target_leakage"].columns == ["refund_issued"]


def test_conflicting_labels():
    df = _clean(50)
    dup = df.iloc[[0]].copy()
    dup["customer_id"] = "C99999"
    dup["churned"] = "1" if df.loc[0, "churned"] == "0" else "0"
    res, found = _checks(pd.concat([df, dup], ignore_index=True))
    assert found["conflicting_labels"].count == 2


def test_imbalance_and_rare_classes():
    df = _clean(600); df["churned"] = "0"; df.loc[:4, "churned"] = "1"
    res, found = _checks(df)
    assert "class_imbalance" in found and "rare_classes" in found


def test_placeholders_and_sentinels():
    df = _clean(); df.loc[:9, "age"] = "-999"; df.loc[20:22, "plan"] = "N/A"
    res, found = _checks(df)
    vals = {d["column"]: d["cells"] for d in found["placeholders"].details}
    assert vals == {"age": 10, "plan": 3}


def test_large_real_value_is_not_a_sentinel():
    df = pd.DataFrame({"id": [str(i) for i in range(1_000_100)][-2000:], "v": [str(i) for i in range(999000, 1001000)]})
    res, found = _checks(df, {"target": None, "id": "id", "time": None})
    assert "placeholders" not in found


def test_mixed_types_single_bad_value():
    df = _clean(); df.loc[3, "income"] = "50k"
    res, found = _checks(df)
    assert found["mixed_types"].details[0]["examples"] == "50k"


def test_category_variants():
    df = _clean(); df.loc[:5, "plan"] = "basic "
    res, found = _checks(df)
    assert found["category_variants"].columns == ["plan"]


def test_id_problems_block():
    df = _clean(); df.loc[1, "customer_id"] = df.loc[0, "customer_id"]; df.loc[2, "customer_id"] = ""
    res, found = _checks(df)
    assert {"id_duplicates", "id_missing"} <= set(found)
    assert res.verdict == NOT_READY


def test_measurements_are_not_called_id_like():
    res, found = _checks(_clean())
    assert "id_like_features" not in found  # income is unique per row but is a measurement


def test_bad_and_future_dates():
    df = _clean(); df.loc[0, "signup_date"] = "not a date"; df.loc[1, "signup_date"] = "2999-01-01"
    res, found = _checks(df)
    assert {"bad_dates", "future_dates"} <= set(found)


def test_space_only_and_duplicates_warn():
    df = _clean(); df.loc[5, "plan"] = "   "
    df = pd.concat([df, df.iloc[[7]]], ignore_index=True)
    res, found = _checks(df)
    assert res.verdict in (READY_WITH_WARNINGS, NOT_READY)
    assert found["space_only"].count == 1 and found["duplicate_rows"].count == 1


def test_result_is_json_serialisable():
    import json
    df = _clean(); df.loc[0, "age"] = "-999"
    json.dumps(run_checks(df, infer_roles(df)).to_dict())
