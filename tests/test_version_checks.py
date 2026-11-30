"""Tests for core/version_checks.py: release gate (VERSION) and train/test gate (SPLIT)."""

import numpy as np
import pandas as pd
import pytest

from core.checks import BLOCKING, WARNING, INFO, READY, READY_WITH_WARNINGS, NOT_READY
from core.parsing import parse_csv_file
from core.version_checks import SPLIT, VERSION, run_version_checks


def frame(**cols) -> pd.DataFrame:
    return pd.DataFrame({k: [str(v) for v in vals] for k, vals in cols.items()}, dtype=object)


def ids(result):
    return {i.check: i for i in result.issues}


def base(n=200, seed=0, offset=0):
    rng = np.random.default_rng(seed)
    return frame(
        customer_id=[f"C{i + offset:05d}" for i in range(n)],
        age=rng.integers(18, 70, n),
        income=rng.normal(50000, 8000, n).round(0),
        plan=rng.choice(["basic", "plus", "pro"], n, p=[0.5, 0.3, 0.2]),
        churned=rng.choice(["0", "1"], n, p=[0.7, 0.3]),
    )


ROLES = {"target": "churned", "id": "customer_id", "time": None}


# --- zero mutation ------------------------------------------------------------
@pytest.mark.parametrize("mode", [VERSION, SPLIT])
def test_inputs_are_not_modified(mode):
    b, a = base(), base(seed=1, offset=150)
    b0, a0 = b.copy(deep=True), a.copy(deep=True)
    run_version_checks(b, a, mode, ROLES)
    pd.testing.assert_frame_equal(b, b0)
    pd.testing.assert_frame_equal(a, a0)


# --- VERSION ------------------------------------------------------------------
def test_same_distribution_new_rows_is_ready():
    r = run_version_checks(base(seed=0), base(seed=1, offset=1000), VERSION, ROLES)
    assert r.verdict == READY, [i.title for i in r.issues]


def test_removed_column_blocks_added_column_is_note():
    b = base()
    a = b.drop(columns=["income"]).assign(region="north")
    r = ids(run_version_checks(b, a, VERSION, ROLES))
    assert r["columns_removed"].severity == BLOCKING and r["columns_removed"].columns == ["income"]
    assert r["columns_added"].severity == INFO


def test_reordered_columns_warn():
    b = base()
    a = b[["churned", "customer_id", "age", "income", "plan"]]
    assert ids(run_version_checks(b, a, VERSION, ROLES))["columns_reordered"].severity == WARNING


def test_row_drop_warns():
    b = base()
    r = ids(run_version_checks(b, b.head(100), VERSION, ROLES))
    assert "rows_dropped" in r


def test_type_change_warns():
    b = base()
    a = b.assign(age=["unknown"] * len(b))
    assert "type_changed" in ids(run_version_checks(b, a, VERSION, ROLES))


def test_missing_jump_warns_then_blocks():
    b = base()
    a = b.copy()
    a.loc[:19, "income"] = ""                # +10 pts
    r = ids(run_version_checks(b, a, VERSION, ROLES))
    assert r["missing_increased"].severity == WARNING
    assert len(r["missing_increased"].rows) == 20
    a.loc[:99, "income"] = "   "             # +50 pts, space-only counts as empty
    assert ids(run_version_checks(b, a, VERSION, ROLES))["missing_increased"].severity == BLOCKING


def test_unit_change_is_a_mean_shift():
    b = base()
    a = b.assign(income=(pd.to_numeric(b["income"]) / 1000).round(2).astype(str))   # dollars → thousands
    issue = ids(run_version_checks(b, a, VERSION, ROLES))["numeric_shift"]
    assert issue.columns == ["income"]


def test_new_category_flags_rows():
    b = base()
    a = b.copy()
    a.loc[:4, "plan"] = "enterprise"
    issue = ids(run_version_checks(b, a, VERSION, ROLES))["categories_changed"]
    assert issue.columns == ["plan"] and issue.rows == [0, 1, 2, 3, 4]


def test_id_columns_never_produce_category_noise():
    b, a = base(n=30), base(n=30, seed=1, offset=500)
    r = run_version_checks(b, a, VERSION, {"target": None, "id": None, "time": None})
    assert not any("customer_id" in i.columns for i in r.issues)


def test_new_label_in_version_warns():
    b = base()
    a = b.copy()
    a.loc[:2, "churned"] = "2"
    assert ids(run_version_checks(b, a, VERSION, ROLES))["target_unseen_classes"].severity == WARNING


# --- SPLIT --------------------------------------------------------------------
def test_clean_split_is_ready():
    full = base(n=400)
    r = run_version_checks(full.iloc[:300], full.iloc[300:].reset_index(drop=True), SPLIT, ROLES,
                           names=("train", "test"))
    assert r.verdict == READY, [i.title for i in r.issues]


def test_overlap_by_id_blocks():
    full = base(n=400)
    train, test = full.iloc[:300], full.iloc[280:].reset_index(drop=True)
    issue = ids(run_version_checks(train, test, SPLIT, ROLES, names=("train", "test")))["split_overlap"]
    assert issue.severity == BLOCKING and issue.count == 20 and issue.rows == list(range(20))


def test_overlap_without_id_matches_feature_rows():
    full = base(n=400)
    train = full.iloc[:300].drop(columns="customer_id")
    test = full.iloc[290:].drop(columns="customer_id").reset_index(drop=True)
    r = run_version_checks(train, test, SPLIT, {"target": "churned"})
    assert ids(r)["split_overlap"].count >= 10


def test_split_with_different_columns_blocks():
    full = base(n=400)
    r = run_version_checks(full.iloc[:300], full.iloc[300:].drop(columns="plan"), SPLIT, ROLES)
    assert ids(r)["split_columns_differ"].severity == BLOCKING


def test_class_only_in_test_blocks():
    full = base(n=400)
    test = full.iloc[300:].reset_index(drop=True)
    test.loc[:3, "churned"] = "2"
    assert ids(run_version_checks(full.iloc[:300], test, SPLIT, ROLES))["target_unseen_classes"].severity == BLOCKING


def test_class_missing_from_test_warns():
    full = base(n=400)
    test = full.iloc[300:]
    test = test[test["churned"] == "0"]
    r = ids(run_version_checks(full.iloc[:300], test, SPLIT, ROLES))
    assert r["target_missing_classes"].severity == WARNING


def test_time_overlap_in_split_warns():
    dates = pd.date_range("2024-01-01", periods=400, freq="D").strftime("%Y-%m-%d")
    full = base(n=400).assign(signup_date=list(dates))
    roles = {**ROLES, "time": "signup_date"}
    shuffled = full.sample(frac=1, random_state=0)
    r = ids(run_version_checks(shuffled.iloc[:300], shuffled.iloc[300:].reset_index(drop=True), SPLIT, roles))
    assert r["split_time_overlap"].severity == WARNING
    r = run_version_checks(full.iloc[:300], full.iloc[300:].reset_index(drop=True), SPLIT, roles)
    assert "split_time_overlap" not in ids(r)


def test_fixture_files():
    b = parse_csv_file(open("M3C4_BEFORE.csv", "rb").read()).df
    a = parse_csv_file(open("M3C4_AFTER.csv", "rb").read()).df
    r = run_version_checks(b, a, VERSION, {"id": "row_id"})
    assert r.verdict == NOT_READY
    assert ids(r)["columns_removed"].columns == ["legacy_note"]
    assert ids(run_version_checks(b, a, SPLIT, {"id": "row_id"}))["split_overlap"].count == 4


def test_bad_mode_raises():
    with pytest.raises(ValueError):
        run_version_checks(base(), base(), "other")


# --- UI (AppTest) ---------------------------------------------------------------
def _compare_app(at_files):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()
    mode_ctrl = at.segmented_control[0]
    mode_ctrl.set_value([o for o in mode_ctrl.options if "Compare" in o][0])
    at.run()
    at.file_uploader[0].upload("train.csv", at_files[0])
    at.file_uploader[1].upload("test.csv", at_files[1])
    at.run()
    return at


def _verdict(at):
    return " ".join(m.value for m in at.markdown if "datascope-verdict-label" in m.value)


def test_compare_page_shows_verdict_and_split_mode_finds_overlap():
    train = b"id,x,y\n" + b"".join(f"{i},{i % 5},{i % 2}\n".encode() for i in range(40))
    test = b"id,x,y\n" + b"".join(f"{i},{i % 5},{i % 2}\n".encode() for i in range(35, 60))
    at = _compare_app((train, test))
    assert not at.exception
    assert "Ready" in _verdict(at)                       # as versions: same columns, no shift
    at.segmented_control(key="compare_gate_mode").set_value("split").run()
    assert not at.exception
    assert "Not ready" in _verdict(at)
    assert any("also appear" in e.label for e in at.expander)
    labels = [b.label for b in at.download_button]
    assert "Download report (HTML)" in labels and "Download results (JSON)" in labels


# --- Train / validation / test -----------------------------------------------------
from core.version_checks import run_split_checks


def test_three_way_clean_split_is_ready():
    full = base(n=600)
    tr, va, te = full.iloc[:400], full.iloc[400:500].reset_index(drop=True), full.iloc[500:].reset_index(drop=True)
    r = run_split_checks(tr, te, va, ROLES)
    assert r.verdict == READY, [i.title for i in r.issues]


def test_three_way_finds_each_leak_and_points_at_the_right_file():
    full = base(n=600)
    tr = full.iloc[:400]
    va = full.iloc[390:500].reset_index(drop=True)              # 10 rows shared with train
    te = pd.concat([full.iloc[495:600], full.iloc[0:3]]).reset_index(drop=True)   # 5 shared with val, 3 with train
    r = run_split_checks(tr, te, va, ROLES)
    overlaps = {(i.details[0]["matched_on"], i.source, i.count) for i in r.issues if i.check == "split_overlap"}
    assert ('ID "customer_id"', "validation", 10) in overlaps    # train ∩ validation, rows from validation
    assert ('ID "customer_id"', "test", 3) in overlaps          # train ∩ test
    assert ('ID "customer_id"', "test", 5) in overlaps          # validation ∩ test
    titles = " ".join(i.title for i in r.issues)
    assert '"validation" also appear in "train"' in titles and '"test" also appear in "validation"' in titles
    assert r.verdict == NOT_READY


def test_without_validation_matches_two_file_run():
    full = base(n=400)
    tr, te = full.iloc[:300], full.iloc[290:].reset_index(drop=True)
    a = run_split_checks(tr, te, None, ROLES)
    b = run_version_checks(tr, te, SPLIT, ROLES, names=("train", "test"))
    assert [(i.check, i.count) for i in a.issues] == [(i.check, i.count) for i in b.issues]


def test_issues_carry_their_source_file():
    b, a = base(), base()
    a.loc[:4, "plan"] = "enterprise"
    r = run_version_checks(b, a, VERSION, ROLES, names=("old", "new"))
    assert {i.source for i in r.issues} == {"new"}


def test_cli_three_way(tmp_path, capsys):
    import json
    import datascope_cli
    full = base(n=600)
    paths = {}
    for name, part in (("train", full.iloc[:400]), ("val", full.iloc[395:500]), ("test", full.iloc[500:])):
        paths[name] = tmp_path / f"{name}.csv"
        part.to_csv(paths[name], index=False)
    code = datascope_cli.main(["compare", str(paths["train"]), str(paths["test"]), "--split",
                               "--val", str(paths["val"]), "--id", "customer_id", "--out", str(tmp_path)])
    assert code == 2
    assert '"val" also appear in "train"' in capsys.readouterr().out
    record = json.loads(next(tmp_path.glob("*_readiness.json")).read_text(encoding="utf-8"))
    assert [f["role"] for f in record["files"]] == ["training set", "validation set", "test set"]
    assert datascope_cli.main(["compare", str(paths["train"]), str(paths["test"]), "--val", str(paths["val"])]) == 3


def test_app_split_mode_accepts_validation_file():
    full = base(n=600)
    to_b = lambda d: d.to_csv(index=False).encode()   # noqa: E731
    at = _compare_app((to_b(full.iloc[:400]), to_b(full.iloc[500:])))
    at.segmented_control(key="compare_gate_mode").set_value("split").run()
    val_up = [u for u in at.file_uploader if u.key and u.key.startswith("gate_val_")][0]
    val_up.upload("validation.csv", to_b(full.iloc[390:500])).run()
    assert not at.exception
    assert "Not ready" in _verdict(at)
    assert any('"validation" also appear in "train"' in e.label for e in at.expander)
    assert any('Example rows from "validation"' in c.value for c in at.caption)


# --- Near duplicates and groups ---------------------------------------------------------
def test_reexported_rows_with_new_ids_are_near_duplicates():
    full = base(n=500)
    train, test = full.iloc[:400], full.iloc[400:].reset_index(drop=True)
    copies = train.iloc[:6].copy()
    copies["customer_id"] = [f"NEW{i}" for i in range(6)]            # same record, new ID
    copies["plan"] = copies["plan"].str.upper() + " "                 # and messier text
    test = pd.concat([test, copies], ignore_index=True)
    r = ids(run_version_checks(train, test, SPLIT, ROLES))
    assert "split_overlap" not in r                                   # IDs differ
    nd = r["split_near_duplicates"]
    assert nd.count == 6 and nd.rows == list(range(100, 106)) and nd.severity == WARNING


def test_exact_shared_rows_are_not_double_counted():
    full = base(n=500)
    r = ids(run_version_checks(full.iloc[:400], full.iloc[390:].reset_index(drop=True), SPLIT, ROLES))
    assert r["split_overlap"].count == 10
    assert "split_near_duplicates" not in r


def test_coarse_features_do_not_produce_chance_matches():
    rng = np.random.default_rng(0)
    coarse = frame(customer_id=[f"C{i}" for i in range(600)], a=rng.choice(["x", "y"], 600),
                   b=rng.choice(["p", "q"], 600), churned=rng.choice(["0", "1"], 600))
    r = run_version_checks(coarse.iloc[:400], coarse.iloc[400:].reset_index(drop=True), SPLIT,
                           {"target": "churned", "id": "customer_id"})
    assert "split_near_duplicates" not in ids(r)


def test_group_on_both_sides_blocks():
    full = base(n=500).assign(household=[f"H{i // 4}" for i in range(500)])   # 4 rows per household
    train, test = full.iloc[:402], full.iloc[402:].reset_index(drop=True)    # household H100 is split
    r = ids(run_version_checks(train, test, SPLIT, {**ROLES, "group": "household"}))
    g = r["split_group_overlap"]
    assert g.severity == BLOCKING and g.details[0]["shared_groups"] == 1 and g.count == 2
    assert "categories_changed" not in r                                   # group column is not a category
    clean = run_version_checks(full.iloc[:400], full.iloc[400:].reset_index(drop=True), SPLIT,
                               {**ROLES, "group": "household"})
    assert "split_group_overlap" not in ids(clean)


def test_group_ignored_in_version_mode():
    full = base(n=200).assign(household=[f"H{i // 4}" for i in range(200)])
    r = run_version_checks(full, full.copy(), VERSION, {**ROLES, "group": "household"})
    assert "group" not in r.roles


def test_cli_group_flag(tmp_path, capsys):
    import datascope_cli
    full = base(n=500).assign(household=[f"H{i // 4}" for i in range(500)])
    a, b = tmp_path / "train.csv", tmp_path / "test.csv"
    full.iloc[:402].to_csv(a, index=False)
    full.iloc[402:].to_csv(b, index=False)
    assert datascope_cli.main(["compare", str(a), str(b), "--split", "--id", "customer_id",
                               "--group", "household"]) == 2
    assert "group" in capsys.readouterr().out


def test_single_feature_never_produces_near_duplicates():
    rng = np.random.default_rng(3)
    one = frame(customer_id=[f"C{i}" for i in range(800)], x=rng.normal(0, 1, 800).round(2),
                churned=rng.choice(["0", "1"], 800))
    r = run_version_checks(one.iloc[:600], one.iloc[600:].reset_index(drop=True), SPLIT,
                           {"target": "churned", "id": "customer_id"})
    assert "split_near_duplicates" not in ids(r)
