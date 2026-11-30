"""Readiness report: provenance is complete, HTML is escaped, JSON round-trips."""
import hashlib
import json

import pandas as pd

from core.checks import run_checks
from core.readiness_report import build_record, to_html, to_json

RAW = b"id,label,city\n1,0,<script>x</script>\n2,1,Paris\n3,,Rome\n"


def _record():
    df = pd.DataFrame({"id": ["1", "2", "3"], "label": ["0", "1", ""], "city": ["<script>x</script>", "Paris", "Rome"]})
    res = run_checks(df, {"target": "label", "id": "id", "time": None})
    return build_record(res, "data.csv", RAW, ",", "utf-8", ".")


def test_provenance():
    rec = _record()
    assert rec["file"]["sha256"] == hashlib.sha256(RAW).hexdigest()
    assert rec["file"]["bytes"] == len(RAW)
    assert rec["file"]["rows"] == 3 and rec["file"]["columns"] == 3
    assert rec["settings"] == {"delimiter": "comma", "encoding": "utf-8", "decimal_separator": "."}
    assert rec["roles"]["target"] == "label"
    assert rec["verdict"] == "Not ready"


def test_json_round_trip():
    rec = json.loads(to_json(_record()))
    assert rec["counts"]["blocking"] >= 1
    assert any(i["check"] == "target_missing" for i in rec["issues"])


def test_html_is_escaped_and_complete():
    page = to_html(_record()).decode()
    assert "<script>x</script>" not in page
    assert hashlib.sha256(RAW).hexdigest() in page
    assert "How each check works" in page and "Not ready" in page
