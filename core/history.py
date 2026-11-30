"""
Check history: a local record of past readiness checks, per dataset.

Saving is always an explicit action (a button in the app, --history in the CLI,
Result.save_to_history() in Python). Entries are small JSON lines with the verdict,
counts, finding types and the file's SHA-256: no data values are stored. Location:
~/.datascope/history/<dataset>.jsonl, or $DATASCOPE_HISTORY_DIR if set.

"Dataset" is the file name without extension, so customers_2024-06.csv and
customers_2024-07.csv are different datasets, while re-exports of customers.csv
share one history.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from core.checks import BLOCKING, INFO, WARNING, CheckResult

MAX_ENTRIES = 200


def history_dir() -> Path:
    custom = os.environ.get("DATASCOPE_HISTORY_DIR")
    return Path(custom) if custom else Path.home() / ".datascope" / "history"


def dataset_key(file_name: str) -> str:
    stem = file_name.rsplit(".", 1)[0] if "." in file_name else file_name
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "dataset"


def _path(file_name: str, directory: Optional[Path] = None) -> Path:
    return (directory or history_dir()) / f"{dataset_key(file_name)}.jsonl"


def make_entry(result: CheckResult, file_name: str, sha256: str, size: int) -> Dict:
    return {
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "file": file_name,
        "sha256": sha256,
        "bytes": size,
        "rows": result.n_rows,
        "columns": result.n_cols,
        "roles": {k: v for k, v in result.roles.items() if v},
        "verdict": result.verdict,
        "counts": result.counts,
        "findings": {i.check: {"severity": i.severity, "title": i.title, "count": i.count} for i in result.issues},
    }


def load(file_name: str, directory: Optional[Path] = None) -> List[Dict]:
    """Saved entries for this dataset, oldest first. Unreadable lines are skipped."""
    path = _path(file_name, directory)
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def save(entry: Dict, directory: Optional[Path] = None) -> Path:
    """
    Append an entry. Re-saving the same file content with the same roles replaces the
    earlier entry instead of adding a duplicate.
    """
    path = _path(entry["file"], directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = [e for e in load(entry["file"], directory)
               if not (e.get("sha256") == entry["sha256"] and e.get("roles") == entry["roles"])]
    entries = (entries + [entry])[-MAX_ENTRIES:]
    tmp = path.with_suffix(".jsonl.tmp")
    tmp.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")
    tmp.replace(path)
    return path


def diff(previous: Dict, current: Dict) -> Dict[str, List[Dict]]:
    """Findings that are new, resolved, or changed in size since the previous entry."""
    a, b = previous.get("findings", {}), current.get("findings", {})
    new = [{"check": k, **b[k]} for k in b if k not in a]
    resolved = [{"check": k, **a[k]} for k in a if k not in b]
    changed = [{"check": k, "title": b[k]["title"], "before": a[k]["count"], "after": b[k]["count"]}
               for k in b if k in a and a[k]["count"] != b[k]["count"]]
    order = {BLOCKING: 0, WARNING: 1, INFO: 2}
    new.sort(key=lambda x: order.get(x["severity"], 3))
    resolved.sort(key=lambda x: order.get(x["severity"], 3))
    return {"new": new, "resolved": resolved, "changed": changed}
