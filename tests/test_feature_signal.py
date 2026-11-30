"""Feature signal: scores ordered sensibly, robust to many-valued noise, input untouched."""

import json

import numpy as np
import pandas as pd

import datascope_cli
from core.feature_signal import feature_signal, label_for


def data(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    age = rng.integers(18, 80, n)
    y = (age + rng.normal(0, 10, n) > 50).astype(int)
    return pd.DataFrame({
        "id": [str(i) for i in range(n)],
        "age": age.astype(str),
        "noise": rng.normal(size=n).round(3).astype(str),
        "city": rng.choice(list("ABCDEFGH"), n),
        "leak": np.where(y == 1, "approved", "rejected"),
        "many_values_noise": [f"v{k}" for k in rng.integers(0, 1500, n)],
        "y": y.astype(str),
    })


def scores(rows):
    return {r["column"]: r["score"] for r in rows}


def test_ranking_and_labels():
    rows = feature_signal(data(), {"target": "y", "id": "id"})
    s = scores(rows)
    assert rows[0]["column"] == "leak" and s["leak"] > 0.95
    assert rows[0]["signal"].startswith("Near-perfect")
    assert s["age"] > 0.2
    assert s["noise"] < 0.02 and s["city"] < 0.02
    assert s["many_values_noise"] < 0.02            # bias correction: many values alone is not signal
    assert "id" not in s and "y" not in s


def test_missing_cells_can_carry_signal():
    df = data()
    df.loc[df["y"] == "1", "noise"] = ""               # empty exactly when y == 1
    assert scores(feature_signal(df, {"target": "y", "id": "id"}))["noise"] > 0.9


def test_numeric_target_is_binned():
    df = data()
    df["income"] = (pd.to_numeric(df["age"]) * 1000 + np.random.default_rng(1).normal(0, 500, len(df))).round(2).astype(str)
    s = scores(feature_signal(df.drop(columns=["y"]), {"target": "income", "id": "id"}))
    assert s["age"] > 0.5 and s["noise"] < 0.05


def test_no_target_or_tiny_or_single_class_returns_empty():
    df = data()
    assert feature_signal(df, {"target": None}) == []
    assert feature_signal(df.head(5), {"target": "y"}) == []
    assert feature_signal(df.assign(y="1"), {"target": "y"}) == []


def test_input_not_modified():
    df = data(500)
    before = df.copy(deep=True)
    feature_signal(df, {"target": "y", "id": "id"})
    pd.testing.assert_frame_equal(df, before)


def test_label_bands():
    assert label_for(0.95).startswith("Near-perfect")
    assert label_for(0.2) == "Strong" and label_for(0.05) == "Moderate" and label_for(0.0) == "Little or none"


def test_cli_prints_and_records_signal(tmp_path, capsys):
    p = tmp_path / "d.csv"
    data(800).to_csv(p, index=False)
    datascope_cli.main(["check", str(p), "--target", "y", "--id", "id", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "Feature signal" in out and "possible leakage" in out
    record = json.loads((tmp_path / "d_readiness.json").read_text(encoding="utf-8"))
    assert record["feature_signal"][0]["column"] == "leak"
    assert "Feature signal" in (tmp_path / "d_readiness.html").read_text(encoding="utf-8")


def test_app_shows_signal_table():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.file_uploader[0].upload("d.csv", data(800).to_csv(index=False).encode())
    at.run()
    target = [s for s in at.selectbox if s.key and s.key.startswith("role_target_")][0]
    target.set_value("y").run()
    assert not at.exception
    assert any(e.label.startswith('Feature signal toward "y"') for e in at.expander)
    assert any("Near-perfect" in w.value and "leak" in w.value for w in at.warning)
