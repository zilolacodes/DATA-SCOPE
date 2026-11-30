"""Dataset card: complete, reproducible, and free of row-level values."""

import numpy as np
import pandas as pd

import datascope
import datascope_cli
from core.checks import run_checks
from core.dataset_card import build_dataset_card


def data(n=300):
    rng = np.random.default_rng(1)
    return pd.DataFrame({
        "customer_id": [f"SECRET-ID-{i:05d}" for i in range(n)],
        "email": [f"person{i}@private.example" for i in range(n)],
        "age": rng.integers(18, 80, n).astype(str),
        "y": rng.choice(["churn", "stay"], n, p=[0.2, 0.8]),
    })


def card(df=None, **kw):
    df = data() if df is None else df
    r = run_checks(df, {"target": "y", "id": "customer_id"})
    return build_dataset_card(r, df, {"name": "c.csv", "sha256": "f" * 64, "bytes": 123, "read_as": "comma"},
                              app_version="t", **kw)


def test_sections_and_reproduction_command():
    text = card()
    for heading in ("## Summary", "## Source and purpose ✎", "## Columns", "## Target", "## Readiness findings",
                    "## Known limitations ✎", "## Reproducibility"):
        assert heading in text
    assert "`" + "f" * 64 + "`" in text
    assert "--target y --id customer_id" in text
    assert "| churn |" in text and "| stay |" in text      # class names are the only values shown


def test_no_row_level_values_leak_into_the_card():
    text = card()
    assert "SECRET-ID" not in text and "private.example" not in text and "person1" not in text


def test_numeric_target_and_no_target():
    df = data().assign(y=[str(i * 1.5) for i in range(300)])
    assert "is numeric" in card(df)
    r = run_checks(data(), {"target": None})
    text = build_dataset_card(r, data(), {"name": "c.csv"})
    assert "No target column was set" in text


def test_cli_and_api_write_the_card(tmp_path):
    p = tmp_path / "c.csv"
    data().to_csv(p, index=False)
    datascope_cli.main(["check", str(p), "--target", "y", "--out", str(tmp_path / "o")])
    assert (tmp_path / "o" / "c_dataset_card.md").read_text(encoding="utf-8").startswith("# Dataset card: c.csv")
    r = datascope.check(p, target="y")
    assert "## Columns" in r.save_dataset_card(tmp_path / "card.md").read_text(encoding="utf-8")


def test_app_offers_the_card():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    at.file_uploader[0].upload("c.csv", data().to_csv(index=False).encode())
    at.run()
    assert not at.exception
    assert any(b.label == "Dataset card (.md)" for b in at.download_button)
