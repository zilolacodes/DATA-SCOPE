# DATA-SCOPE roadmap

**Positioning:** a local readiness check for training data. Before you train, it tells you whether a file,
a new export, or a train/test split is safe to use, and shows the rows behind every finding.
Nothing leaves the computer and no file is ever changed.

**Primary user:** an ML engineer or data scientist preparing tabular data.
**Secondary user:** an analyst or reviewer who needs a reproducible sign-off.

**Will not become:** a cleaning or ETL tool, a monitoring service, a notebook replacement, or a cloud product.

Status key: ✅ done · 🔨 in this release · ⏭ next · 🕓 later

---

## Phase 1: Trustworthy verdicts (1.0 to 1.2)

| | Item | Why it matters |
|---|---|---|
| ✅ | Zero-mutation parsing; empty vs space-only; exact ID matching | Results can be trusted to describe the file as it is |
| ✅ | Readiness verdict for one file: label, leakage, ID, placeholder, type, category and date checks | Turns a profile into a decision |
| ✅ | Column roles (target, ID, time), guessed and confirmable | Training checks need to know what each column is |
| ✅ | HTML and JSON report with SHA-256, settings and method notes | Reproducible evidence for a reviewer, professor or client |
| ✅ | Compare: verdict for a new version (removed columns, empty-cell jumps, shifts, new categories) | Catches a broken export before it reaches training |
| ✅ | Compare: train/test split check (shared rows, unseen classes, time order) | Prevents inflated test scores, the most expensive silent bug in ML |
| ✅ | Shifts require ≥ 3 standard errors as well as size (1 false alarm in 200) | Alerts people ignore are worse than none |
| ✅ | Command line with exit codes 0/1/2/3 | Gate a training script or CI job on the verdict |
| ✅ | Launchers for Windows, macOS and Linux | Runs without a terminal |
| ✅ | Two-file checks 10× faster (6.8 s → 0.6 s on 39 MB) | Large files stay interactive |

## Phase 2: Daily use (1.3)

| | Item | Why it matters |
|---|---|---|
| ✅ | Faster file loading (2.3 s → 1.3 s on 39 MB) | Reading was the slowest step on large files |
| ✅ | Parquet and Excel (.xlsx) input in the app and CLI | Most ML training data is stored as Parquet, not CSV |
| ✅ | Saved settings: roles, ignored columns and thresholds in `datascope_settings.json`, used by the app and the CLI (`--settings`) | The same rules every run, shared with teammates and CI |
| ✅ | Three-file split check (train / validation / test) in one run | Validation leaks are as common as test leaks |
| ⏭ | Port or remove the 9 legacy root `test_*.py` files (4 fail against the current UI) | One trustworthy test suite |
| ✅ | Refresh README screenshots | Current images show the old UI |

| ✅ | Page speed on large files: Check 114 s → 11 s, Compare 37 s → 13 s on 39 MB (identical results, tested) | A 200 MB file must stay usable |

## Phase 3: Depth for ML (1.4 to 1.5)

| | Item | Why it matters |
|---|---|---|
| ✅ | Near-duplicate rows across splits (same features after trimming and case-folding) | Exact matching misses re-exported copies |
| ✅ | Group leakage: the same customer or patient in train and test under different row IDs | A common, hard-to-see leak |
| ✅ | Feature-target signal summary (mutual information per feature) | Spot useless and suspiciously strong features early |
| ✅ | "Fix script" export: one pandas file that applies every suggested fix, written as a new file | Moves from diagnosis to action without breaking zero-mutation |
| ✅ | History: saved run summaries and what changed since the previous export (opt-in, no data values stored) | Turns a one-off check into a habit |

| ✅ | Split maker: random-stratified, group and time splits (+ validation), copies kept together, leak-checked, zip export | Closes the loop: from "your split leaks" to a split that does not |
| ✅ | Dataset card: Markdown datasheet with findings and reproduction command, no row-level data | Documentation a reviewer, client or thesis needs |
| ✅ | Theme button in the header (instant, no menu flash); usage statistics turned off | Usability and the no-network promise |

## Phase 4: Distribution (2.0)

| | Item | Why it matters |
|---|---|---|
| ✅ | Installable package with a Python API (`pip install -e .`, `datascope.check(df)`) | Use it inside notebooks and pipelines |
| 🕓 | Single-file desktop build (PyInstaller) | No Python install needed |
| ✅ | PDF export of the report (print styling: browser Print → Save as PDF, A4, no split findings) | Some reviewers require PDF |
| ✅ | Custom checks without code: column rules (range, allowed values, pattern, not empty, unique) in the settings file | Teams add their own rules without forking |
| ✅ | Python custom checks: `custom_checks/*.py` with `check(df, roles)`; failures reported as warnings | For rules a table cannot express |

---

## Decisions on record
- File size limit is 200 MB (raised from 5 MB).
- Theme names "Electric Emerald / Dark Forest" and "Warm Cream / Slate Editorial" are internal only; the UI says Light and Dark.
- Any future "fix" feature writes a new file; the source is never modified.
- No telemetry of any kind.
