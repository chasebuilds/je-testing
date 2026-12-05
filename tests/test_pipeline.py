import csv
import json
from pathlib import Path

import pytest

from je_testing.cli import main
from je_testing.evaluate import evaluate, to_markdown
from je_testing.generate import PLANT_COUNTS, generate, read_labels, write_dataset

EM_DASH = chr(0x2014)


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    base = tmp_path_factory.mktemp("je")
    data = base / "data"
    out = base / "out"
    assert main(["generate", "--out", str(data), "--seed", "5"]) == 0
    assert main(["run", str(data / "gl.csv"), "--coa", str(data / "coa.csv"), "--config",
                 str(data / "config.toml"), "--out", str(out)]) == 0
    return data, out


def test_generator_is_deterministic_and_balanced_except_plants():
    a, la = generate(11)
    b, lb = generate(11)
    assert a == b and la == lb
    kinds = {k for ls in la.values() for k in ls}
    assert kinds == set(PLANT_COUNTS)
    totals: dict[str, list] = {}
    for ln in a:
        t = totals.setdefault(ln.entry_id, [0, 0])
        t[0] += ln.debit
        t[1] += ln.credit
    unbalanced = {e for e, (d, c) in totals.items() if d != c}
    assert unbalanced == {e for e, ls in la.items() if "unbalanced" in ls}


def test_synthetic_users_are_role_ids():
    lines, _ = generate(2)
    users = {ln.user for ln in lines}
    assert users <= {"ap_clerk1", "ap_clerk2", "ar_clerk1", "ar_clerk2", "gl_acct1", "gl_acct2", "controller",
                     "payroll_sys", "batch"}


def test_outputs_exist(run_dir):
    _, out = run_dir
    for name in ("results.json", "report.html", "workpaper.xlsx", "csv/top_n.csv", "csv/unbalanced.csv",
                 "csv/benford_2digit.csv", "csv/scores.csv"):
        assert (out / name).exists(), name
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert res["population"]["entries"] > 2000
    assert len(res["top_n"]) == 25
    top = res["entries"][0]
    assert top["score"] >= res["entries"][-1]["score"]
    assert top["reasons"] and all(":" in r for r in top["reasons"])


def test_score_is_weighted_sum(run_dir):
    _, out = run_dir
    res = json.loads((out / "results.json").read_text(encoding="utf-8"))
    w = res["weights"]
    for e in res["entries"]:
        assert e["score"] == sum(w[t] for t in e["tests"])


def test_html_is_self_contained(run_dir):
    _, out = run_dir
    html = (out / "report.html").read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html
    assert "prefers-color-scheme: dark" in html and 'data-theme="dark"' in html
    assert "backdrop-filter" in html
    assert EM_DASH not in html


def test_html_escapes_injected_text(tmp_path):
    data = tmp_path / "d"
    paths = write_dataset(data, seed=3)
    text = paths["gl"].read_text(encoding="utf-8").replace("Late accrual", "</script><img src=x onerror=alert(1)>")
    paths["gl"].write_text(text, encoding="utf-8")
    out = tmp_path / "o"
    assert main(["run", str(paths["gl"]), "--config", str(paths["config"]), "--out", str(out), "--no-xlsx",
                 "--top", "500"]) == 0
    html = (out / "report.html").read_text(encoding="utf-8")
    assert r"\u003c/script\u003e\u003cimg" in html
    assert "</script><img" not in html
    assert html.count("</script>") == 2


def test_xlsx_sheets_and_guard(run_dir, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    _, out = run_dir
    wb = openpyxl.load_workbook(out / "workpaper.xlsx")
    for name in ("Summary", "Top_N", "Benford_1digit", "Benford_2digit", "unbalanced", "split_entries"):
        assert name in wb.sheetnames
    data = tmp_path / "d"
    paths = write_dataset(data, seed=4)
    text = paths["gl"].read_text(encoding="utf-8").replace("Late accrual", "=1+1")
    paths["gl"].write_text(text, encoding="utf-8")
    o2 = tmp_path / "o"
    assert main(["run", str(paths["gl"]), "--config", str(paths["config"]), "--out", str(o2)]) == 0
    wb2 = openpyxl.load_workbook(o2 / "workpaper.xlsx")
    cells = [c.value for ws in wb2.worksheets for row in ws.iter_rows() for c in row]
    assert not any(isinstance(v, str) and v.startswith("=") for v in cells)
    assert any(isinstance(v, str) and v.startswith("'=1+1") for v in cells)
    rows = list(csv.reader((o2 / "csv" / "top_n.csv").open(encoding="utf-8")))
    assert not any(c.startswith("=") for r in rows for c in r)


def test_cli_errors_cleanly(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("x,y\n1,2\n", encoding="utf-8")
    assert main(["run", str(bad), "--out", str(tmp_path / "o")]) == 2
    assert "missing required" in capsys.readouterr().err


def test_eval_finds_every_plant_on_one_seed(tmp_path):
    rep = evaluate([2], Path(tmp_path))
    for tid, m in rep["pooled"].items():
        assert m["recall"] == 1.0, tid
    assert rep["pooled"]["unbalanced"]["precision"] == 1.0
    assert rep["pooled"]["duplicate_exact"]["precision"] == 1.0
    md = to_markdown(rep)
    assert "| unbalanced |" in md and "top-A" in md
    labels = read_labels(tmp_path / "seed2" / "labels.csv")
    assert len(labels) == rep["runs"][0]["anomalous"]
