import csv
from decimal import Decimal
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from je_testing.config import ConfigError, config_from_toml, load_config
from je_testing.exports import write_csv
from je_testing.loaders import LoadError, load_coa, load_gl, parse_amount
from je_testing.safe import child_path, guard_cell, safe_name


@pytest.mark.parametrize("value", ["=SUM(A1)", "+1", "-2+3", "@cmd", "\tx", "\rx", "\uff1d1"])
def test_guard_cell_prefixes_formulas(value):
    assert guard_cell(value) == "'" + value


@pytest.mark.parametrize("value", ["plain", "", "JE000001", 5, Decimal("-3.50"), 2.5, None])
def test_guard_cell_leaves_safe_values(value):
    assert guard_cell(value) == value


def test_csv_export_is_guarded(tmp_path):
    p = tmp_path / "x.csv"
    write_csv(p, ["a", "b"], [["=HYPERLINK(\"x\")", Decimal("-5.00")]])
    rows = list(csv.reader(p.open(encoding="utf-8")))
    assert rows[1][0].startswith("'=")
    assert rows[1][1] == "-5.00"


@pytest.mark.parametrize(
    ("raw", "want"),
    [("CON", "_CON"), ("nul.csv", "_nul.csv"), ("a/b\\c.csv", "a_b_c.csv"), ("..", "file"),
     ("../../etc", "_.._etc"), ("ok-name.csv", "ok-name.csv"), ("trail. ", "trail"), ("a:b*c?.csv", "a_b_c_.csv")],
)
def test_safe_name(raw, want):
    assert safe_name(raw) == want


@pytest.mark.parametrize("flavour", [PureWindowsPath, PurePosixPath])
def test_child_path_stays_inside(flavour):
    base = flavour("C:/out/csv") if flavour is PureWindowsPath else flavour("/tmp/out/csv")
    for name in ("../evil.csv", "..\\evil.csv", "sub/inner.csv", "C:\\abs.csv", "/abs.csv", "unbalanced.csv"):
        p = child_path(base, name)
        assert p.parent == base
        assert p.name == safe_name(name)
        assert p.name not in ("", ".", "..")


def test_windows_and_posix_names_agree():
    for raw in ("benford_2digit.csv", "a<b>.csv", "LPT1.txt"):
        assert PureWindowsPath(safe_name(raw)).name == PurePosixPath(safe_name(raw)).name == safe_name(raw)


@pytest.mark.parametrize(("raw", "want"), [("1,234.50", "1234.50"), ("(12.00)", "-12.00"), ("", "0"),
                                            ("$5", "5"), (3.1, "3.10"), (None, "0")])
def test_parse_amount(raw, want):
    assert parse_amount(raw) == Decimal(want)


def test_load_gl_csv_with_bom_and_aliases(tmp_path):
    p = tmp_path / "gl.csv"
    p.write_text("\ufeffJE_ID,Effective Date,Posting Timestamp,Posted By,GL Account,Dr,Cr,Memo,Source\n"
                 "J1,2025-01-02,2025-01-02T09:00:00,u1,6200,\"1,000.00\",,x,AP\n"
                 "J1,2025-01-02,2025-01-02T09:00:00,u1,2000,,\"1,000.00\",x,AP\n", encoding="utf-8")
    lines = load_gl(p)
    assert [ln.line for ln in lines] == [1, 2]
    assert lines[0].debit == Decimal("1000.00") and lines[1].credit == Decimal("1000.00")
    assert lines[0].source == "ap"


def test_load_gl_missing_column(tmp_path):
    p = tmp_path / "gl.csv"
    p.write_text("entry_id,date\nJ1,2025-01-01\n", encoding="utf-8")
    with pytest.raises(LoadError, match="missing required"):
        load_gl(p)


def test_load_gl_bad_date_reports_row(tmp_path):
    p = tmp_path / "gl.csv"
    p.write_text("entry_id,date,posted_at,user,account,debit,credit\nJ1,01/02/2025,2025-01-02 09:00,u,1,1,0\n",
                 encoding="utf-8")
    with pytest.raises(LoadError, match="row 2"):
        load_gl(p)


def test_xlsx_roundtrip(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from datetime import datetime

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["entry_id", "line", "date", "posted_at", "user", "account", "debit", "credit", "description"])
    ws.append(["J1", 1, datetime(2025, 1, 2), datetime(2025, 1, 2, 9, 30), "u1", 6200, 150.25, None, "d"])
    ws.append(["J1", 2, datetime(2025, 1, 2), datetime(2025, 1, 2, 9, 30), "u1", 2000, None, 150.25, "d"])
    p = tmp_path / "gl.xlsx"
    wb.save(p)
    lines = load_gl(p)
    assert lines[0].account == "6200" and lines[0].debit == Decimal("150.25")
    assert lines[0].posted_at == datetime(2025, 1, 2, 9, 30)


def test_load_coa(tmp_path):
    p = tmp_path / "coa.csv"
    p.write_text("account,name,type\n1000,Cash,Cash\n4000,Sales,revenue\n", encoding="utf-8")
    assert load_coa(p)["1000"]["type"] == "cash"


def test_config_rejects_unknown_keys():
    with pytest.raises(ConfigError, match="unknown key"):
        config_from_toml("[round]\nmultipls = [1000]\n")
    with pytest.raises(ConfigError, match="unknown weight"):
        config_from_toml("[weights]\nfoo = 1\n")
    with pytest.raises(ConfigError, match="must be a number"):
        config_from_toml('[duplicates]\nnear_days = "3"\n')


def test_config_overrides(tmp_path):
    p = Path(tmp_path) / "c.toml"
    p.write_text("[weights]\nunbalanced = 9\n[thresholds]\napproval = [5000]\n", encoding="utf-8")
    cfg = load_config(p)
    assert cfg.weights["unbalanced"] == 9 and cfg.weights["weekend"] == 2
    assert cfg.thresholds.approval == [5000]
