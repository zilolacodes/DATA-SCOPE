"""Split maker: methods, no leaks (checked by DATA-SCOPE's own split checks), copies kept together."""

import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest

from core.splitter import SplitError, export_zip, make_split
from core.version_checks import run_split_checks

LEAKS = {"split_overlap", "split_near_duplicates", "split_group_overlap", "target_unseen_classes"}


def data(n=600, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({
        "id": [f"C{i:05d}" for i in range(n)],
        "household": [f"H{i // 3:04d}" for i in range(n)],
        "date": (pd.Timestamp("2023-01-01") + pd.to_timedelta(rng.integers(0, 500, n), "D")).strftime("%Y-%m-%d"),
        "x": rng.normal(0, 1, n).round(4).astype(str),
        "y": rng.choice(["a", "b", "c"], n, p=[0.6, 0.3, 0.1]),
    })
    return pd.concat([d, d.iloc[[5, 6, 7]]], ignore_index=True)        # 3 exact duplicates


def leaks(res, group=None):
    p = res.parts
    r = run_split_checks(p["train"], p["test"], p.get("validation"),
                         {"target": "y", "id": "id", "time": "date", "group": group},
                         names=("train", "test", "validation"))
    return {i.check for i in r.issues} & LEAKS


@pytest.mark.parametrize("method, kw", [("random", {"target": "y"}), ("group", {"group": "household"}),
                                        ("time", {"time": "date"})])
@pytest.mark.parametrize("val", [0.0, 0.15])
def test_every_method_is_leak_free_and_keeps_every_row(method, kw, val):
    df = data()
    res = make_split(df, method, 0.2, val, **kw)
    assert not leaks(res, kw.get("group"))
    assert sum(res.sizes().values()) + res.left_out == len(df)
    assert ("validation" in res.parts) == (val > 0)
    for part in res.parts.values():
        assert list(part.columns) == list(df.columns)


def test_stratified_keeps_class_shares():
    res = make_split(data(), "random", 0.25, 0.0, target="y")
    assert res.stratified
    share = lambda d: d["y"].value_counts(normalize=True)   # noqa: E731
    tr, te = share(res.parts["train"]), share(res.parts["test"])
    assert (tr - te).abs().max() < 0.02


def test_duplicates_and_shared_ids_stay_together():
    df = data()
    res = make_split(df, "random", 0.3, 0.2, target="y")
    homes = {}
    for name, part in res.parts.items():
        for row in part.itertuples(index=False):
            homes.setdefault(tuple(row), set()).add(name)
    assert all(len(v) == 1 for v in homes.values())
    assert any("exact duplicates" in n for n in res.notes)
    df2 = df.copy()
    df2.loc[10, "x"] = "changed"; df2.loc[10, "id"] = df2.loc[11, "id"]  # same ID, different row
    res2 = make_split(df2, "random", 0.3, 0.0, target="y", id_col="id")
    where = {n for n, p in res2.parts.items() if (p["id"] == df2.loc[11, "id"]).any()}
    assert len(where) == 1


def test_time_split_puts_latest_rows_in_test():
    res = make_split(data(), "time", 0.2, 0.1, time="date")
    tr, va, te = (pd.to_datetime(res.parts[k]["date"]) for k in ("train", "validation", "test"))
    assert tr.max() <= va.min() and va.max() <= te.min()


def test_time_split_reports_unreadable_dates():
    df = data()
    df.loc[:9, "date"] = "not a date"
    res = make_split(df, "time", 0.2, 0.0, time="date")
    assert res.left_out == 10 and any("no readable date" in n for n in res.notes)


def test_same_seed_same_split_and_source_untouched():
    df = data()
    before = df.copy()
    a = make_split(df, "random", 0.2, 0.0, target="y", seed=7)
    b = make_split(df, "random", 0.2, 0.0, target="y", seed=7)
    c = make_split(df, "random", 0.2, 0.0, target="y", seed=8)
    pd.testing.assert_frame_equal(a.parts["test"], b.parts["test"])
    assert not a.parts["test"].equals(c.parts["test"])
    pd.testing.assert_frame_equal(df, before)


@pytest.mark.parametrize("kw, msg", [
    ({"method": "nope"}, "Method must be"),
    ({"test_size": 0}, "between 0 and 1"),
    ({"test_size": 0.5, "val_size": 0.45}, "at least 10%"),
    ({"method": "group"}, "Choose a group column"),
    ({"method": "time"}, "Choose a time column"),
    ({"target": "missing"}, "not in the file"),
])
def test_clear_errors(kw, msg):
    args = {"method": "random", "test_size": 0.2, "val_size": 0.0, **kw}
    with pytest.raises(SplitError, match=msg):
        make_split(data(), **args)


def test_group_split_needs_every_row_to_have_a_group():
    df = data()
    df.loc[0, "household"] = ""
    with pytest.raises(SplitError, match="no value"):
        make_split(df, "group", 0.2, group="household")


def test_zip_contents():
    res = make_split(data(), "random", 0.2, 0.1, target="y")
    z = zipfile.ZipFile(io.BytesIO(export_zip(res, "customers.csv", "a" * 64)))
    assert sorted(z.namelist()) == ["customers_test.csv", "customers_train.csv", "customers_validation.csv",
                                    "split_report.json"]
    report = json.loads(z.read("split_report.json"))
    assert report["source"]["sha256"] == "a" * 64 and report["method"] == "random" and report["seed"] == 42
    back = pd.read_csv(io.BytesIO(z.read("customers_test.csv")), dtype=str, keep_default_na=False,
                       encoding="utf-8-sig")
    assert back["id"].str.startswith("C").all() and len(back) == res.sizes()["test"]


def test_app_split_tool():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    at.file_uploader[0].upload("customers.csv", data().to_csv(index=False).encode())
    at.run()
    [b for b in at.button if b.key and b.key.startswith("split_go_")][0].click().run()
    assert not at.exception
    assert any("no shared rows" in s.value for s in at.success)
    assert any(d.label.startswith("Download split") for d in at.download_button)


def test_cli_split_writes_files(tmp_path, capsys):
    import datascope_cli
    p = tmp_path / "customers.csv"
    data().to_csv(p, index=False)
    out = tmp_path / "out"
    code = datascope_cli.main(["split", str(p), "--method", "group", "--group", "household", "--target", "y",
                               "--id", "id", "--val-size", "0.1", "--out", str(out)])
    assert code == 0
    assert sorted(f.name for f in out.iterdir()) == ["customers_test.csv", "customers_train.csv",
                                                      "customers_validation.csv", "split_report.json"]
    assert "Split check:" in capsys.readouterr().out
    assert datascope_cli.main(["split", str(p), "--method", "group", "--out", str(out), "--no-guess"]) == 3


def test_api_make_split():
    import datascope
    parts, check = datascope.make_split(data(), "time", time="date", target="y", id="id")
    assert set(parts) == {"train", "test"} and check.ok
    with pytest.raises(datascope.SplitError):
        datascope.make_split(data(), "group")
