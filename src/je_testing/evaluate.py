"""Score the tests against planted labels from the synthetic generator.

The same author wrote the generator and the tests, so this mostly checks that the
pipeline finds what was planted and how much natural noise each test picks up.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from je_testing.config import load_config
from je_testing.engine import analyze
from je_testing.generate import read_labels, write_dataset
from je_testing.loaders import load_coa, load_gl
from je_testing.rules import TEST_IDS

# Which planted kinds count as true positives for each test.
# backdated plants are also posted after their period closed, so after_close owns both.
TARGETS: dict[str, set[str]] = {
    "round_amount": {"round"},
    "weekend": {"weekend"},
    "holiday": {"holiday"},
    "after_hours": {"after_hours"},
    "below_threshold": {"below_threshold"},
    "split_entries": {"split"},
    "unbalanced": {"unbalanced"},
    "duplicate_exact": {"duplicate_exact"},
    "duplicate_near": {"duplicate_near"},
    "rare_user_account": {"rare_user_account"},
    "manual_revenue_cash": {"manual_revenue_cash"},
    "after_close": {"after_close", "backdated"},
    "backdated": {"backdated"},
    "seldom_used_account": {"seldom_used"},
    "benford_spike": {"benford"},
}


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r


def eval_seed(seed: int, work: Path) -> dict:
    paths = write_dataset(work / f"seed{seed}", seed=seed)
    res = analyze(load_gl(paths["gl"]), load_config(paths["config"]), load_coa(paths["coa"]))
    labels = read_labels(paths["labels"])
    per_test = {}
    for tid in TEST_IDS:
        truth = {e for e, ls in labels.items() if ls & TARGETS[tid]}
        got = set(res.hits[tid])
        per_test[tid] = {"tp": len(got & truth), "fp": len(got - truth), "fn": len(truth - got),
                         "fp_clean": len(got - set(labels))}
    anomalous = set(labels)
    ranked = [s.entry.entry_id for s in res.scored]
    n_anom = len(anomalous)
    ks = {"top-50": 50, "top-100": 100, "top-A": n_anom, "top-2A": 2 * n_anom}
    topk = {name: len(anomalous & set(ranked[:k])) / n_anom for name, k in ks.items()}
    return {
        "seed": seed,
        "entries": len(res.entries),
        "anomalous": n_anom,
        "flagged": len(res.flagged),
        "per_test": per_test,
        "topk": topk,
        "benford": {n: {"mad": b.mad, "conformity": b.conformity, "p": b.p_value, "spikes": b.spikes}
                    for n, b in res.benford.items()},
    }


def evaluate(seeds: list[int], work: Path | None = None) -> dict:
    if work is None:
        with tempfile.TemporaryDirectory(prefix="je-eval-") as tmp:
            return evaluate(seeds, Path(tmp))
    runs = [eval_seed(s, work) for s in seeds]
    pooled = {}
    for tid in TEST_IDS:
        tp = sum(r["per_test"][tid]["tp"] for r in runs)
        fp = sum(r["per_test"][tid]["fp"] for r in runs)
        fn = sum(r["per_test"][tid]["fn"] for r in runs)
        clean = sum(r["per_test"][tid]["fp_clean"] for r in runs)
        p, rc = _prf(tp, fp, fn)
        pooled[tid] = {"tp": tp, "fp": fp, "fp_clean": clean, "fn": fn, "precision": p, "recall": rc}
    return {"seeds": seeds, "runs": runs, "pooled": pooled}


def to_markdown(report: dict) -> str:
    lines = [f"Seeds: {', '.join(map(str, report['seeds']))}", "",
             "| test | TP | FP | of which clean | FN | precision | recall |", "|---|---:|---:|---:|---:|---:|---:|"]
    for tid, m in report["pooled"].items():
        lines.append(f"| {tid} | {m['tp']} | {m['fp']} | {m['fp_clean']} | {m['fn']} | "
                     f"{m['precision']:.2f} | {m['recall']:.2f} |")
    lines += ["", "| seed | entries | planted anomalous | flagged | " + " | ".join(
        k for k in report["runs"][0]["topk"]) + " |"]
    lines.append("|---:|---:|---:|---:|" + "---:|" * len(report["runs"][0]["topk"]))
    for r in report["runs"]:
        lines.append(f"| {r['seed']} | {r['entries']} | {r['anomalous']} | {r['flagged']} | "
                     + " | ".join(f"{v:.2f}" for v in r["topk"].values()) + " |")
    lines += ["", "| seed | Benford 1-digit MAD | conformity | Benford 2-digit MAD | conformity | 2-digit spikes |",
              "|---:|---:|---|---:|---|---|"]
    for r in report["runs"]:
        b1, b2 = r["benford"][1], r["benford"][2]
        lines.append(f"| {r['seed']} | {b1['mad']:.4f} | {b1['conformity']} | {b2['mad']:.5f} | "
                     f"{b2['conformity']} | {', '.join(map(str, b2['spikes'])) or 'none'} |")
    return "\n".join(lines)
