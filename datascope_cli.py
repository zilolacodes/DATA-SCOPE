"""
DATA-SCOPE command line: the same checks as the app, without the browser.

    python datascope_cli.py check   data.csv                 [--target y] [--id id] [--time date]
    python datascope_cli.py compare previous.csv new.csv     [--target y] [--id id]
    python datascope_cli.py split   data.csv --method random|group|time [--test-size 0.2] [--val-size 0.1] --out DIR
    python datascope_cli.py compare train.csv test.csv --split [--val val.csv] [--target y] [--id id] [--time date]

Column roles are guessed exactly as in the app unless given, or loaded from a settings
file saved in the app (--settings datascope_settings.json). Add --out DIR to write
the HTML and JSON reports (with SHA-256 of every input file).

Exit codes, for scripts and CI:
    0  Ready
    1  Ready with warnings   (0 with --allow-warnings)
    2  Not ready
    3  the file could not be read, or a bad argument

Example: only train when the new export passes.
    python datascope_cli.py compare data/approved.csv data/new.csv --out reports && python train.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core.checks import BLOCKING, INFO, NOT_READY, READY, READY_WITH_WARNINGS, WARNING, infer_roles, run_checks
from core.parsing import parse_csv_file
from core import history
from core.column_rules import apply_rules
from core.plugins import apply_custom_checks
from core.splitter import SplitError, export_zip, make_split
from core.dataset_card import build_dataset_card
from core.feature_signal import feature_signal
from core.profiling import get_column_quality_profile
from core.fix_script import build_fix_script, fix_count
from core.readiness_report import APP_VERSION, build_pair_record, build_record, to_html, to_json
from core.settings import Settings, SettingsError
from core.version_checks import SPLIT, THRESHOLDS, VERSION, run_split_checks, run_version_checks

EXIT = {READY: 0, READY_WITH_WARNINGS: 1, NOT_READY: 2}
TAG = {BLOCKING: "BLOCKING", WARNING: "WARNING ", INFO: "NOTE    "}
DELIMS = {"comma": ",", "semicolon": ";", "tab": "\t", "pipe": "|", "auto": "auto"}


class InputError(Exception):
    pass


def _read(path: str, delimiter: str):
    p = Path(path)
    if not p.is_file():
        raise InputError(f"{path}: file not found")
    raw = p.read_bytes()
    res = parse_csv_file(raw, delimiter=delimiter, filename=p.name)
    if res.error or res.df is None:
        raise InputError(f"{path}: {res.error or 'could not be read'}")
    return p.name, raw, res


def _roles(args, df, saved=None):
    """Priority: --target/--id/--time, then the settings file, then a guess (unless --no-guess)."""
    guess = infer_roles(df, args.decimal) if not args.no_guess else {"target": None, "id": None, "time": None}
    saved = saved or {}
    roles = {k: getattr(args, k) or saved.get(k) or guess.get(k) for k in ("target", "id", "time", "group")}
    for k in ("target", "id", "time", "group"):
        v = getattr(args, k)
        if v is not None and v not in df.columns:
            raise InputError(f"--{k} column '{v}' is not in the file")
    return roles


def _settings(args, columns):
    """(saved roles, ignored columns, threshold overrides, column rules) from --settings, or empty."""
    if not args.settings:
        return {}, (), {}, []
    try:
        s = Settings.load(args.settings)
    except OSError as exc:
        raise InputError(f"{args.settings}: {exc.strerror or exc}") from exc
    except SettingsError as exc:
        raise InputError(f"{args.settings}: {exc}") from exc
    roles, ignore, notes = s.apply(columns)
    for note in notes:
        print(f"Note: {note}", file=sys.stderr)
    return roles, ignore, s.thresholds, s.column_rules


def _print(result, header: str, quiet: bool) -> None:
    if quiet:
        print(result.verdict)
        return
    c = result.counts
    roles = ", ".join(f"{k}={v}" for k, v in result.roles.items() if v) or "none"
    print(f"\n{header}\nRoles: {roles}\n")
    print(f"{result.verdict.upper()}  ({c[BLOCKING]} blocking, {c[WARNING]} warnings, {c[INFO]} notes, "
          f"{len(result.passed)} passed)\n")
    for i in result.issues:
        print(f"  {TAG[i.severity]}  {i.title}")
        if i.columns:
            cols = ", ".join(map(str, i.columns[:6])) + (" …" if len(i.columns) > 6 else "")
            print(f"            columns: {cols}")
    if result.issues:
        print()


def _history(result, name: str, raw: bytes, quiet: bool) -> None:
    import hashlib
    entry = history.make_entry(result, name, hashlib.sha256(raw).hexdigest(), len(raw))
    earlier = [e for e in history.load(name) if e.get("sha256") != entry["sha256"]]
    path = history.save(entry)
    if quiet:
        return
    if earlier:
        d = history.diff(earlier[-1], entry)
        print(f"Since {earlier[-1]['file']} ({earlier[-1]['checked_at'][:10]}): "
              f"{len(d['new'])} new, {len(d['resolved'])} resolved, {len(d['changed'])} changed findings")
        for f in d["new"]:
            print(f"  NEW       {f['title']}")
        for f in d["resolved"]:
            print(f"  RESOLVED  {f['title']}")
        print()
    print(f"Saved to history: {path}", file=sys.stderr)


def _split(args, delim) -> int:
    import hashlib
    import io
    import zipfile
    name, raw, res = _read(args.file, delim)
    roles = _roles(args, res.df)
    try:
        result = make_split(res.df, args.method, args.test_size, args.val_size, target=roles["target"],
                            group=roles.get("group"), time=roles["time"], seed=args.seed, id_col=roles["id"])
    except SplitError as exc:
        raise InputError(str(exc)) from exc
    p = result.parts
    check = run_split_checks(p["train"], p["test"], p.get("validation"), roles, args.decimal,
                             names=("train", "test", "validation"))
    out = Path(args.out or ".")
    out.mkdir(parents=True, exist_ok=True)
    zipped = export_zip(result, name, hashlib.sha256(raw).hexdigest(), check,
                        "parquet" if res.encoding == "parquet" else "csv")
    with zipfile.ZipFile(io.BytesIO(zipped)) as z:
        z.extractall(out)
        written = z.namelist()
    if not args.quiet:
        sizes = ", ".join(f"{k} {v:,}" for k, v in result.sizes().items())
        print(f"\n{name}: {args.method} split, seed {args.seed} → {sizes}")
        for n in result.notes:
            print(f"  {n}")
        print(f"Split check: {check.verdict}")
        print("Written: " + ", ".join(str(out / w) for w in written) + "\n")
    return EXIT[check.verdict] if check.verdict == NOT_READY else 0


def _write(out: str, stem: str, record) -> None:
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{stem}_readiness.html").write_bytes(to_html(record))
    (d / f"{stem}_readiness.json").write_bytes(to_json(record))
    print(f"Reports written to {d / (stem + '_readiness.html')} and .json", file=sys.stderr)


def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--target", help="Target (label) column. Guessed if omitted.")
    common.add_argument("--id", help="ID column. Guessed if omitted.")
    common.add_argument("--time", help="Time column. Guessed if omitted.")
    common.add_argument("--group", help="With --split: group column (customer, patient); a group in both splits blocks.")
    common.add_argument("--no-guess", action="store_true", help="Do not guess roles that are not given.")
    common.add_argument("--settings", help="Settings file saved from the app (roles, ignored columns, thresholds).")
    common.add_argument("--delimiter", choices=sorted(DELIMS), default="auto")
    common.add_argument("--decimal", choices=[".", ","], default=".", help="Decimal separator (single-file check).")
    common.add_argument("--out", help="Directory for the HTML and JSON reports.")
    common.add_argument("--allow-warnings", action="store_true", help="Exit 0 for 'Ready with warnings'.")
    common.add_argument("--quiet", action="store_true", help="Print only the verdict.")
    common.add_argument("--history", action="store_true",
                        help="check: save a summary of this run to the local history and show what changed "
                             "since the previous export of the same dataset.")

    ap = argparse.ArgumentParser(prog="datascope", description="Local readiness checks for training data.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", parents=[common], help="Check one file.")
    c.add_argument("file")
    m = sub.add_parser("compare", parents=[common], help="Check a second file against a first.")
    m.add_argument("first", help="Previous version, or the training set with --split")
    m.add_argument("second", help="New version, or the test set with --split")
    m.add_argument("--split", action="store_true", help="The files are a training and a test set.")
    m.add_argument("--val", metavar="FILE", help="With --split: a validation set, checked against both other files.")
    sp = sub.add_parser("split", parents=[common], help="Make a leak-free train/test split as new files.")
    sp.add_argument("file")
    sp.add_argument("--method", choices=["random", "group", "time"], default="random",
                    help="random (stratified by target), group (needs --group) or time (needs --time)")
    sp.add_argument("--test-size", type=float, default=0.2, help="Share of rows for the test set (default 0.2)")
    sp.add_argument("--val-size", type=float, default=0.0, help="Share for a validation set (default 0: none)")
    sp.add_argument("--seed", type=int, default=42, help="Same seed, same split (default 42)")

    args = ap.parse_args(argv)
    delim = DELIMS[args.delimiter]
    try:
        if args.cmd == "check":
            name, raw, res = _read(args.file, delim)
            saved, ignore, _, rules = _settings(args, res.df.columns)
            df = res.df.drop(columns=list(ignore)) if ignore else res.df
            result = apply_rules(run_checks(df, _roles(args, df, saved), args.decimal), df, rules, args.decimal)
            result = apply_custom_checks(result, df)
            _print(result, f"{name}: {result.n_rows:,} rows × {result.n_cols} columns", args.quiet)
            if args.history:
                _history(result, name, raw, args.quiet)
            signal = feature_signal(df, result.roles, args.decimal)
            if signal and not args.quiet:
                top = ", ".join(f"{r['column']} {r['score']:.2f}" for r in signal[:5])
                print(f"Feature signal toward \"{result.roles['target']}\" (top 5): {top}")
                for r in signal:
                    if r["score"] >= 0.9:
                        print(f"  CHECK     \"{r['column']}\" almost decides the target ({r['score']:.2f}): possible leakage")
                print()
            if args.out:
                record = build_record(result, name, raw, res.delimiter or ",", res.encoding or "unknown", args.decimal,
                                      ignored=list(ignore), signal=signal, rules=rules)
                _write(args.out, name.rsplit(".", 1)[0], record)
                script = build_fix_script(result, name, res.delimiter, res.encoding, record["file"]["sha256"],
                                          APP_VERSION, ignored=list(ignore))
                card = build_dataset_card(result, df, {"name": name, "sha256": record["file"]["sha256"],
                                                       "bytes": len(raw), "read_as": record["settings"]["delimiter"]},
                                          get_column_quality_profile(df, args.decimal), signal, APP_VERSION,
                                          ignored=list(ignore), rules=rules)
                (Path(args.out) / f"{name.rsplit('.', 1)[0]}_dataset_card.md").write_text(card, encoding="utf-8")
                fix_path = Path(args.out) / f"{name.rsplit('.', 1)[0]}_fix.py"
                fix_path.write_text(script, encoding="utf-8")
                print(f"Fix script written to {fix_path} ({fix_count(result)} automatic fixes; "
                      f"run it next to the data file)", file=sys.stderr)
        elif args.cmd == "split":
            return _split(args, delim)
        else:
            mode = SPLIT if args.split else VERSION
            n1, r1, p1 = _read(args.first, delim)
            n2, r2, p2 = _read(args.second, p1.delimiter or delim)
            stems = (n1.rsplit(".", 1)[0], n2.rsplit(".", 1)[0])
            shared = [c for c in p1.df.columns if c in p2.df.columns]
            saved, ignore, thresholds, _ = _settings(args, shared)
            kept = p2.df.drop(columns=list(ignore)) if ignore else p2.df
            if args.val and mode != SPLIT:
                raise InputError("--val only applies with --split")
            pv = None
            if args.val:
                nv, rv, pv = _read(args.val, p1.delimiter or delim)
                result = run_split_checks(p1.df, p2.df, pv.df, _roles(args, kept, saved), args.decimal,
                                          names=(*stems, nv.rsplit(".", 1)[0]), thresholds=thresholds,
                                          ignore_columns=ignore)
                kind = "train/validation/test split"
            else:
                result = run_version_checks(p1.df, p2.df, mode, _roles(args, kept, saved), args.decimal, names=stems,
                                            thresholds=thresholds, ignore_columns=ignore)
                kind = "train/test split" if mode == SPLIT else "new version"
            _print(result, f"{n1} → {n2}" + (f" (+ {nv})" if pv is not None else "") + f" ({kind})", args.quiet)
            if args.out:
                record = build_pair_record(result, mode, n1, r1, n2, r2, len(p1.df), len(p1.df.columns),
                                           p1.delimiter or ",", (p1.encoding, p2.encoding), args.decimal,
                                           thresholds={**THRESHOLDS, **thresholds}, ignored=list(ignore),
                                           validation=({"name": nv, "raw": rv, "rows": len(pv.df),
                                                        "columns": len(pv.df.columns), "encoding": pv.encoding}
                                                       if pv is not None else None))
                _write(args.out, f"{stems[0]}_vs_{stems[1]}", record)
    except InputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 3

    code = EXIT[result.verdict]
    return 0 if code == 1 and args.allow_warnings else code


if __name__ == "__main__":
    sys.exit(main())
