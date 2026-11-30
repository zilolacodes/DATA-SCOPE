# DATA-SCOPE

Local readiness checks for training data. DATA-SCOPE tells you whether a CSV, Parquet or Excel file is ready to train on,
whether a new export is safe to replace the old one, and whether a train/test split is sound,
and it shows the exact rows behind every finding.

Everything runs on your computer. Files are read, never changed, and nothing is uploaded.

---

## What it does

### Check a dataset
One file in, one verdict out: **Ready**, **Ready with warnings** or **Not ready**.

- **Column roles.** Guesses the target, ID and time columns; you confirm or correct them.
- **Training checks.** Missing labels, single-class targets, class imbalance and rare classes,
  conflicting labels (same features, different target) and a leakage scan (a feature that predicts the target exactly).
- **Data checks.** Missing IDs and repeated IDs, duplicate rows, empty and mostly-empty columns,
  space-only cells, placeholders (`N/A`, `null`, `-999`), numbers stored with stray text,
  the same category spelled several ways, single-value columns, unique-per-row columns,
  unreadable and future dates.
- **Each finding** says why it matters for a model, how to fix it, shows example rows, and often gives the pandas line to fix it.
- **Profile.** Empty and space-only counts per column, numeric summaries (quartiles, IQR outliers), distribution charts.
- **Report.** A self-contained HTML page and a JSON record with the file's SHA-256, the read settings, column roles and every result.
- **Dataset card.** A Markdown datasheet for the file: shape, SHA-256, columns (type, empty share, number of
  distinct values, signal toward the target), target balance, findings and the command to reproduce them, plus
  sections for you to fill in (source, purpose, licence, known biases). It contains no row-level data.
- **Make a train/test split.** Random (stratified by the target), by group (a customer or patient never on both
  sides) or by time (train on the past, test on the future), with an optional validation set and a fixed seed.
  Duplicate rows and rows sharing an ID stay together. The split is checked for leaks before you download it
  as a zip of new files with a `split_report.json`; your file is not changed.
- **History.** **Save this check to history** keeps a summary of the run (verdict, counts, finding types,
  SHA-256; never data values) in `~/.datascope/history`. The next export of the same file then shows which
  findings are new, resolved or changed. Nothing is saved unless you click the button (or use `--history`).
- **Fix script.** A pandas script that applies the suggested fixes (space-only cells and placeholders to empty,
  category spelling, empty and single-value columns, rows without a target or ID, duplicates) and writes
  `<name>_fixed.csv`. Your original is never changed. Fixes that need judgement, such as removing a possible leak,
  are included as comments with what to check first.

### Compare two files
Choose what the two files are:

| | New version of the same data | Training set and test set |
|---|---|---|
| Question | Is the new export safe to use instead of the old one? | Will the test score mean anything? |
| Blocks on | Removed columns, a large jump in empty cells | Rows in both files, a group (customer, patient) in both files, target classes only in the test set, different columns |
| Warns on | Reordered columns, type changes, mean shifts, new or vanished categories, category mix changes, big row drops, new target classes | Re-exported copies (same features, new ID or different spacing), test rows dated before the end of training, classes missing from the test set, mean and category shifts |

In split mode you can add a **validation set**: every pair (train/validation, train/test, validation/test) is
checked for shared rows, and the validation set is compared with training like the test set.

Shifts must be large **and** statistically clear (at least 3 standard errors), so ordinary sampling noise is not reported.

Below the verdict, Compare also shows column changes, empty cells per column, and row-level changes matched by ID
(added, removed, changed, unchanged), with a CSV export of every changed cell and a Markdown summary.

### Settings and column rules
Open **Settings** under the column roles to ignore columns (free text, columns you will drop) and, in Compare,
adjust the thresholds.

On **Check a dataset**, Settings also holds **column rules**: your team's own checks, typed into a table.

| Rule | Value | Example |
|---|---|---|
| `range` | `min..max` (either side may be empty) | `age`: `0..120` |
| `allowed` | values separated by commas | `country`: `UZ, KZ, KG` |
| `pattern` | a regular expression the whole value must match | `customer_id`: `C\d{5}` |
| `not_empty` | (none) | `order_id` |
| `unique` | (none) | `order_id` |

Each rule is **blocking** or a **warning**, and every broken rule becomes a finding with its rows, like the built-in checks.
Empty cells are only judged by `not_empty`, so a missing value is not reported twice.

### Custom checks in Python
For rules a table cannot express (totals that must add up, dates that must be in order), put a `.py` file in
the `custom_checks` folder with a `check(df, roles)` function that returns findings.
`custom_checks/_example_check.py` shows the shape; rename it without the underscore to turn it on.
Custom checks run in the app, the command line and the Python API. A check that fails to load or raises an
error is reported as a warning and skipped, and checks get a copy of the data, so they cannot change it.
Only add files you wrote or trust: they run as normal Python code on your computer. **Save settings** downloads `datascope_settings.json` with the roles, ignored columns,
thresholds and column rules; **Load settings** applies it to the next file. The command line reads the same file:

```bash
python datascope_cli.py compare approved.parquet new.parquet --settings datascope_settings.json
```

### Python API
For notebooks and training scripts. Install once from the project folder with `pip install -e .`
(this also adds a `datascope` command), then:

```python
import datascope

r = datascope.check("train.parquet", target="churned")      # path or DataFrame
r                                                           # in Jupyter: formatted verdict and findings
r.verdict, r.issues, r.signal                               # results as Python objects
r.issues_frame()                                            # findings as a DataFrame
r.save_report("report.html")                                # or .json
r.save_fix_script("fix.py")

datascope.compare("approved.csv", "new_export.csv", id="customer_id")
datascope.split(train_df, test_df, validation=val_df, target="churned", group="household").raise_if_not_ready()
parts, check = datascope.make_split(df, "time", time="signup_date", val_size=0.1)   # parts["train"], ...
r.save_dataset_card("customers_card.md")
```

`raise_if_not_ready()` raises `datascope.DataNotReady` on a blocking finding, so a training script stops
before it trains on bad data (`allow_warnings=False` to stop on warnings too). DataFrames are checked as text,
exactly like a file, and are never modified.

### Command line
The same checks without the browser, for scripts and CI:

```bash
python datascope_cli.py check data.csv --target churned --out reports
python datascope_cli.py compare approved.csv new_export.csv --out reports
python datascope_cli.py compare train.csv test.csv --split --val val.csv --id customer_id --group household
python datascope_cli.py split data.csv --method group --group household --val-size 0.1 --out splits/
```

Roles are guessed as in the app unless given (`--target`, `--id`, `--time`, `--group`, or `--no-guess`).
With `--out`, `check` also writes the fix script.

| Exit code | Meaning |
|---|---|
| 0 | Ready |
| 1 | Ready with warnings (0 with `--allow-warnings`) |
| 2 | Not ready |
| 3 | File not readable, or a bad argument |

Gate a training run on the result:

```bash
python datascope_cli.py compare data/approved.csv data/new.csv --out reports && python train.py
```

---

## Screenshots

**Check a dataset:** column roles, the verdict, and each finding with why it matters and what to do.
![Check a dataset, light theme](screenshots/06_check_verdict_light.png)

**Feature signal:** how much each column tells you about the target; a near-perfect column is flagged as a likely leak.
![Feature signal](screenshots/07_feature_signal_light.png)

**Train / validation / test check** with a group column.
![Split check](screenshots/08_split_check_light.png)

**Dark theme.** Switch with the round button next to **Privacy** in the header (or ⋮ menu → Light / Dark / System).
Your files stay loaded and the choice is remembered.
![Check a dataset, dark theme](screenshots/09_check_verdict_dark.png)

Reports open in any browser; to get a PDF, print the report and choose "Save as PDF".

---

## Install and run

Requires Python 3.11 or newer.

**Windows:** double-click `run_app.bat` (after creating `.venv`, see below).
**macOS:** double-click `run_app.command`. The first time, right-click it and choose Open, because the file is not signed.
**Linux:** run `./run_app.sh`.

The macOS and Linux launchers create `.venv` and install the requirements on first run.

Manual setup (any platform):

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

---

## Tests

```bash
python -m pytest -q
```

The suite in `tests/` has 298 tests: parsing (CSV, Parquet, Excel), profiling, every readiness and two-file check,
settings files, the reports, the command line, both themes, and full app runs through Streamlit's `AppTest`.
It passes on Python 3.11 with the pinned versions in `requirements.txt`.

---

## How values are read

- **Text stays text.** Every cell is read as the exact string in the file. `"001"` stays `"001"`; nothing is trimmed or converted.
- **Empty means empty.** A cell is empty when it holds nothing or only spaces. `0`, `NA` and `null` are values;
  `NA` and `null` are reported as placeholders instead.
- **Rows are matched by ID, not position.** `"007"` and `" 7"` are different IDs; shuffling rows changes nothing.

## Speed

On a 39 MB CSV (300,000 rows × 18 columns), measured from upload to a fully drawn page:

| Page | Before 1.4 | Now | Redraw after a change |
|---|---|---|---|
| Check a dataset | 114 s | 11 s | 1 s |
| Compare (two halves, no shared IDs) | 37 s | 13 s | 2 s |

The profile and record matching now work on whole columns, and on each distinct value once, instead of
cell by cell. Every faster path is tested to give exactly the same results as the original.

## Limits

- Files up to 200 MB: CSV, Parquet, or Excel `.xlsx` (first sheet).
- Parquet and Excel values are converted to text exactly as stored; empty values become empty cells.
- Delimiters (CSV): comma, semicolon, tab, pipe, or auto-detect (from the first 64 KB).
- Encodings: UTF-8 (with or without BOM), Windows-1251 for Cyrillic, otherwise Latin-1 (with a warning).
- The leakage scan finds single columns that determine the target exactly. It cannot find partial leakage or leakage spread across several columns.
