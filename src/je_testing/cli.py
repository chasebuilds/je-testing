"""Command line: generate, run, eval."""

from __future__ import annotations

import argparse
import json
import sys

from je_testing import __version__
from je_testing.config import ConfigError, load_config
from je_testing.engine import analyze
from je_testing.loaders import LoadError, load_coa, load_gl
from je_testing.safe import user_path


def cmd_generate(a: argparse.Namespace) -> int:
    from je_testing.generate import write_dataset

    paths = write_dataset(user_path(a.out), seed=a.seed, year=a.year)
    for k, p in paths.items():
        print(f"{k:7} {p}")
    return 0


def cmd_run(a: argparse.Namespace) -> int:
    from je_testing.exports import write_csvs, write_json, write_xlsx
    from je_testing.html_report import write_html

    cfg = load_config(user_path(a.config) if a.config else None)
    if a.top is not None:
        cfg.general.top_n = a.top
    lines = load_gl(user_path(a.gl))
    coa = load_coa(user_path(a.coa)) if a.coa else None
    history = load_gl(user_path(a.history)) if a.history else None
    res = analyze(lines, cfg, coa, history)
    out = user_path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    written = [*write_csvs(res, out), write_json(res, out), write_html(res, out)]
    if not a.no_xlsx:
        try:
            written.append(write_xlsx(res, out))
        except ImportError:
            print("note: openpyxl not installed, skipped workpaper.xlsx (pip install 'je-testing[xlsx]')",
                  file=sys.stderr)
    print(f"{len(res.entries)} entries, {res.n_lines} lines, {len(res.flagged)} flagged, "
          f"top {len(res.top)} selected")
    for t, h in res.hits.items():
        print(f"  {t:22} {len(h):5}")
    for n, b in res.benford.items():
        print(f"  benford {n}-digit: N={b.n} chi2={b.chi2:.1f} p={b.p_value:.3g} MAD={b.mad:.5f} ({b.conformity})")
    print(f"outputs in {out} ({len(written)} files)")
    return 0


def cmd_eval(a: argparse.Namespace) -> int:
    from je_testing.evaluate import evaluate, to_markdown

    report = evaluate(a.seeds, user_path(a.work) if a.work else None)
    print(to_markdown(report))
    if a.json:
        p = user_path(a.json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="je-testing", description="Journal entry testing for financial audit.")
    p.add_argument("--version", action="version", version=f"je-testing {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write a synthetic GL with planted anomalies and labels")
    g.add_argument("--out", default="out/synthetic", help="output folder (default out/synthetic)")
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--year", type=int, default=2025)
    g.set_defaults(func=cmd_generate)

    r = sub.add_parser("run", help="run all tests on a GL export")
    r.add_argument("gl", help="general ledger lines, .csv or .xlsx")
    r.add_argument("--coa", help="chart of accounts (.csv/.xlsx with account,name,type)")
    r.add_argument("--config", help="TOML settings and weights")
    r.add_argument("--history", help="prior-period GL used as the baseline for rare/seldom tests")
    r.add_argument("--out", default="out/run", help="output folder (default out/run)")
    r.add_argument("--top", type=int, help="override top-N sample size")
    r.add_argument("--no-xlsx", action="store_true", help="skip the xlsx workpaper")
    r.set_defaults(func=cmd_run)

    e = sub.add_parser("eval", help="precision/recall against planted labels")
    e.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    e.add_argument("--work", help="keep generated data here instead of a temp folder")
    e.add_argument("--json", help="also write the full report as JSON")
    e.set_defaults(func=cmd_eval)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (LoadError, ConfigError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
