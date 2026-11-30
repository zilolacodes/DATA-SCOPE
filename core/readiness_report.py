"""
Readiness report: a self-contained HTML page and a JSON record of one check run.

Both carry the provenance a reviewer needs to reproduce the result: the file's
SHA-256, its size and shape, the parse settings, the column roles, the app
version and the time of the run.
"""

from __future__ import annotations

import hashlib
import html
import json
from datetime import datetime, timezone
from typing import Dict

from core.checks import CheckResult, BLOCKING, WARNING, INFO

APP_VERSION = "1.3.0"

METHODS = [
    ("Empty cells", "A cell is empty when it holds nothing or only spaces. Values such as \"0\" or \"N/A\" are not empty; N/A is reported as a placeholder."),
    ("Placeholders", "Text such as N/A, null, ?, unknown (ignoring case and surrounding spaces), and the numbers -999, -9999, -99999, 999999 and 9999999 when they are more than 10 times the column's 99th percentile."),
    ("Mixed types", "A column where at least 50% of filled cells are numbers but some are not (placeholders excluded)."),
    ("Category spelling", "Text columns with up to 1,000 distinct values where two or more values become identical after trimming spaces and ignoring case."),
    ("Unique per row", "A text column, or a column named like an ID, whose filled values are all different and that is at least 95% filled."),
    ("Class imbalance", "Applies when the target has 2 to 50 distinct values. Warns when the largest class has at least 10 times the rows of the smallest, and when any class has fewer than 10 rows."),
    ("Conflicting labels", "Rows whose feature values are identical (target, ID and time columns excluded) but whose targets differ."),
    ("Leakage scan", "A feature with between 2 distinct values and half the row count, where every value maps to exactly one target value. The scan cannot detect leakage that is only partial or that comes from a combination of columns."),
    ("Dates", "Values in the time column that cannot be read as dates, and dates later than the time of the run."),
]


def _format_name(delimiter, encoding) -> str:
    """How the file was read, for the report's 'Read as' line."""
    if encoding in ("parquet", "excel"):
        return encoding
    return {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}.get(delimiter, repr(delimiter))


def file_fingerprint(raw: bytes) -> Dict:
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def build_record(result: CheckResult, file_name: str, raw: bytes, delimiter: str,
                 encoding: str, decimal_separator: str, ignored: list = None, signal: list = None,
                 rules: list = None) -> Dict:
    delim_name = _format_name(delimiter, encoding)
    return {
        "report": "DATA-SCOPE readiness report",
        "app_version": APP_VERSION,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "file": {"name": file_name, **file_fingerprint(raw),
                 "rows": result.n_rows, "columns": result.n_cols},
        "settings": {"delimiter": delim_name, "encoding": encoding, "decimal_separator": decimal_separator},
        **result.to_dict(),
        "column_rules": rules or [],
        "feature_signal": signal or [],
        "ignored_columns": ignored or [],
        "note": "The file was read only; its contents were not changed.",
    }


def build_pair_record(result: CheckResult, mode: str, first_name: str, first_raw: bytes,
                      second_name: str, second_raw: bytes, first_rows: int, first_cols: int,
                      delimiter: str, encodings: tuple, decimal_separator: str,
                      thresholds: Dict = None, ignored: list = None, validation: Dict = None) -> Dict:
    """Record for a two-file run (core.version_checks). The verdict applies to the second file."""
    from core.version_checks import SPLIT, THRESHOLDS
    delim_name = _format_name(delimiter, encodings[0])
    roles = ("training set", "test set") if mode == SPLIT else ("previous version", "new version")
    files = [
        {"role": roles[0], "name": first_name, **file_fingerprint(first_raw),
         "rows": first_rows, "columns": first_cols, "encoding": encodings[0]},
        {"role": roles[1], "name": second_name, **file_fingerprint(second_raw),
         "rows": result.n_rows, "columns": result.n_cols, "encoding": encodings[1]},
    ]
    if validation:
        # validation = {"name", "raw", "rows", "columns", "encoding"}
        files.insert(1, {"role": "validation set", "name": validation["name"], **file_fingerprint(validation["raw"]),
                         "rows": validation["rows"], "columns": validation["columns"],
                         "encoding": validation.get("encoding")})
    return {
        "report": "DATA-SCOPE readiness report",
        "kind": ("train/validation/test split" if validation else "train/test split") if mode == SPLIT else "new version",
        "app_version": APP_VERSION,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": files,
        "file": {"name": f"{first_name} vs {second_name}", "sha256": "", "bytes": 0,
                 "rows": result.n_rows, "columns": result.n_cols},
        "settings": {"delimiter": delim_name, "encoding": " / ".join(e or "unknown" for e in encodings),
                     "decimal_separator": decimal_separator},
        "thresholds": thresholds or THRESHOLDS,
        "ignored_columns": ignored or [],
        **result.to_dict(),
        "note": "Both files were read only; their contents were not changed.",
    }


def to_json(record: Dict) -> bytes:
    return json.dumps(record, indent=2, ensure_ascii=False, default=str).encode("utf-8")


_SEV_LABEL = {BLOCKING: "Blocking", WARNING: "Warning", INFO: "Info"}
_SEV_COLOR = {BLOCKING: "#B42318", WARNING: "#B54708", INFO: "#475467"}
_VERDICT_COLOR = {"Ready": "#067647", "Ready with warnings": "#B54708", "Not ready": "#B42318"}


def _e(x) -> str:
    return html.escape(str(x))


def _details_table(rows) -> str:
    if not rows:
        return ""
    keys = list(rows[0].keys())
    head = "".join(f"<th>{_e(k.replace('_', ' ').capitalize())}</th>" for k in keys)
    body = "".join("<tr>" + "".join(f"<td>{_e(r.get(k, ''))}</td>" for k in keys) + "</tr>" for r in rows[:30])
    more = f"<p class='muted'>{len(rows) - 30} more not shown.</p>" if len(rows) > 30 else ""
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{more}"


def to_html(record: Dict) -> bytes:
    f, st_ = record["file"], record["settings"]
    roles = record["roles"]
    counts = record["counts"]
    issues_html = []
    for i in record["issues"]:
        sev = i["severity"]
        code = f"<pre><code>{_e(i['code'])}</code></pre>" if i.get("code") else ""
        cols = f"<p class='muted'>Columns: {_e(', '.join(map(str, i['columns'])))}</p>" if i["columns"] else ""
        issues_html.append(f"""
        <section class="issue">
          <div class="sev" style="color:{_SEV_COLOR[sev]};border-color:{_SEV_COLOR[sev]}">{_SEV_LABEL[sev]}</div>
          <h3>{_e(i['title'])}</h3>
          {cols}
          <p><strong>Why it matters.</strong> {_e(i['why'])}</p>
          <p><strong>What to do.</strong> {_e(i['fix'])}</p>
          {_details_table(i.get('details') or [])}
          {code}
        </section>""")
    passed = "".join(f"<li>{_e(p)}</li>" for p in record["passed_checks"])
    methods = "".join(f"<dt>{_e(n)}</dt><dd>{_e(d)}</dd>" for n, d in METHODS)
    role_txt = ", ".join(f"{k}: {_e(v)}" for k, v in roles.items() if v) or "none set"
    verdict = record["verdict"]
    sig = record.get("feature_signal") or []
    signal_html = ""
    if sig:
        rows = "".join(
            f"<tr><td>{_e(r['column'])}</td><td><div class='bar'><span style='width:{r['score'] * 100:.1f}%'></span></div>"
            f"{r['score']:.3f}</td><td>{_e(r['signal'])}</td><td>{_e(r['kind'])}</td><td>{r['empty_share']:.0%}</td></tr>"
            for r in sig)
        signal_html = ("<h2>Feature signal</h2><p class='muted'>Share of the target's uncertainty each column removes "
                       "on its own (normalised mutual information, bias-corrected). Single columns only.</p>"
                       "<table><thead><tr><th>Column</th><th>Signal</th><th>Reading</th><th>Type</th><th>Empty</th>"
                       f"</tr></thead><tbody>{rows}</tbody></table>")
    crules = record.get("column_rules") or []
    rules_row = ("<tr><td>Column rules</td><td>" + "<br>".join(
        _e(f"{r['column']}: {r['rule']} {r['value']}".strip() + f" ({r['severity']})") for r in crules) + "</td></tr>"
        if crules else "")
    ign = record.get("ignored_columns") or []
    ignored_row = (f"<tr><td>Ignored columns</td><td>{_e(', '.join(map(str, ign)))} (left out of every check)</td></tr>"
                   if ign else "")
    if st_["delimiter"] in ("parquet", "excel"):
        read_as = (f"{_e(st_['delimiter'].capitalize())} file; every value converted to text exactly as stored, "
                   f"empty values as empty cells")
    else:
        read_as = f"{_e(st_['delimiter'])}-separated, {_e(st_['encoding'])}, decimal separator \"{_e(st_['decimal_separator'])}\""
    if record.get("files"):
        from core.version_checks import METHODS as PAIR_METHODS
        methods = "".join(f"<dt>{_e(n)}</dt><dd>{_e(d)}</dd>" for n, d in PAIR_METHODS)
        rows = "".join(
            f"<tr><td>{_e(x['role'].capitalize())}</td><td>{_e(x['name'])}</td><td>{x['rows']:,} × {x['columns']:,}</td>"
            f"<td>{x['bytes']:,} bytes</td><td class='hash'>{_e(x['sha256'])}</td></tr>" for x in record["files"])
        files_html = (f"<h2>Files ({_e(record.get('kind', ''))})</h2><table><thead><tr><th>Role</th><th>Name</th>"
                      f"<th>Rows × columns</th><th>Size</th><th>SHA-256</th></tr></thead><tbody>{rows}</tbody></table>"
                      f"<table class='meta'><tbody><tr><td>Read as</td><td>{read_as}</td></tr>"
                      f"<tr><td>Column roles</td><td>{role_txt}</td></tr>{ignored_row}{rules_row}</tbody></table>"
                      f"<p class='muted'>The verdict applies to the {_e(' and '.join(x['role'] for x in record['files'][1:]))}.</p>")
    else:
        files_html = f"""<h2>File</h2>
<table class="meta"><tbody>
<tr><td>Name</td><td>{_e(f['name'])}</td></tr>
<tr><td>Size</td><td>{f['bytes']:,} bytes</td></tr>
<tr><td>SHA-256</td><td class="hash">{_e(f['sha256'])}</td></tr>
<tr><td>Shape</td><td>{f['rows']:,} rows × {f['columns']:,} columns</td></tr>
<tr><td>Read as</td><td>{read_as}</td></tr>
<tr><td>Column roles</td><td>{role_txt}</td></tr>{ignored_row}{rules_row}
</tbody></table>"""
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Readiness report - {_e(f['name'])}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body {{ font: 14px/1.55 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #101828; max-width: 880px; margin: 40px auto; padding: 0 24px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }} h2 {{ font-size: 16px; margin: 32px 0 10px; }} h3 {{ font-size: 15px; margin: 6px 0; }}
  .muted {{ color: #475467; }} .verdict {{ font-size: 20px; font-weight: 700; color: {_VERDICT_COLOR.get(verdict, '#101828')}; margin: 20px 0 4px; }}
  table {{ border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 13px; }}
  th, td {{ border-bottom: 1px solid #EAECF0; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #F9FAFB; font-weight: 600; color: #344054; }}
  .meta td:first-child {{ width: 180px; color: #475467; }}
  .issue {{ border: 1px solid #EAECF0; border-radius: 10px; padding: 14px 16px; margin: 12px 0; break-inside: avoid; }}
  .sev {{ display: inline-block; font-size: 11px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; border: 1px solid; border-radius: 999px; padding: 1px 8px; }}
  pre {{ background: #F2F4F7; border-radius: 6px; padding: 8px 10px; overflow-x: auto; font-size: 12.5px; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  dt {{ font-weight: 600; margin-top: 8px; }} dd {{ margin: 2px 0 0; color: #344054; }}
  .bar {{ display: inline-block; width: 120px; height: 8px; background: #EAECF0; border-radius: 4px; margin-right: 8px; vertical-align: middle; }}
  .bar span {{ display: block; height: 100%; background: #475467; border-radius: 4px; }}
  .print-hint {{ font-size: 12px; color: #667085; margin-top: 6px; }}
  @page {{ size: A4; margin: 16mm 14mm; }}
  @media print {{
    body {{ margin: 0; max-width: none; font-size: 11.5px; }}
    .print-hint {{ display: none; }}
    h2 {{ break-after: avoid; }}
    .issue, table, pre {{ break-inside: avoid; }}
    .issue {{ border-color: #D0D5DD; }}
    a {{ color: inherit; text-decoration: none; }}
    * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  }}
  .hash {{ font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12px; word-break: break-all; }}
</style></head><body>
<h1>Readiness report</h1>
<div class="muted">{_e(f['name'])} · checked {_e(record['checked_at'])} · DATA-SCOPE {_e(record['app_version'])}</div>
<div class="print-hint">To save as PDF: print this page (Ctrl+P / Cmd+P) and choose "Save as PDF".</div>
<div class="verdict">{_e(verdict)}</div>
<div class="muted">{counts.get(BLOCKING, 0)} blocking · {counts.get(WARNING, 0)} warnings · {counts.get(INFO, 0)} notes · {len(record['passed_checks'])} checks passed</div>

{files_html}
<p class="muted">{_e(record['note'])}</p>

<h2>Findings</h2>
{''.join(issues_html) or '<p>No issues found.</p>'}

{signal_html}
<h2>Passed checks</h2>
<ul>{passed}</ul>

<h2>How each check works</h2>
<dl>{methods}</dl>
</body></html>"""
    return doc.encode("utf-8")
