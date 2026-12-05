"""Write CSV, JSON and xlsx workpaper outputs. All text cells go through the formula guard."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from je_testing.engine import Results, Scored
from je_testing.rules import TESTS
from je_testing.safe import child_path, guard_cell

ENTRY_COLS = ["rank", "entry_id", "score", "date", "posted_at", "user", "source", "vendor", "amount", "accounts",
              "description", "tests", "reasons"]


def _entry_cells(rank: int, s: Scored) -> list[object]:
    e = s.entry
    return [rank, e.entry_id, s.score, e.date.isoformat(), e.posted_at.isoformat(sep=" "), e.user, e.source,
            e.vendor, e.amount, " ".join(e.accounts), e.description, ", ".join(s.hits), " | ".join(s.reasons())]


def write_csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([guard_cell(h) for h in header])
        for row in rows:
            w.writerow([guard_cell(c) for c in row])


def benford_rows(res: Results, n: int) -> list[list[object]]:
    return [[r["digits"], r["count"], round(r["observed"], 6), round(r["expected"], 6),
             round(r["expected_count"], 2), round(r["z"], 3)] for r in res.benford[n].rows]


BENFORD_HEADER = ["digits", "count", "observed_prop", "expected_prop", "expected_count", "z"]


def hit_rows(res: Results, test_id: str) -> list[list[object]]:
    by_id = {s.entry.entry_id: s for s in res.scored}
    rows = []
    for eid, why in res.hits[test_id].items():
        s = by_id[eid]
        rows.append([eid, s.score, s.entry.date.isoformat(), s.entry.user, s.entry.amount, why])
    rows.sort(key=lambda r: (-r[1], r[0]))
    return rows


HIT_HEADER = ["entry_id", "score", "date", "user", "amount", "detail"]


def write_csvs(res: Results, out: Path) -> list[Path]:
    csv_dir = out / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for t in TESTS:
        p = Path(child_path(csv_dir, f"{t.id}.csv"))
        write_csv(p, HIT_HEADER, hit_rows(res, t.id))
        written.append(p)
    for name, items in (("scores.csv", res.flagged), ("top_n.csv", res.top)):
        p = Path(child_path(csv_dir, name))
        write_csv(p, ENTRY_COLS, [_entry_cells(i, s) for i, s in enumerate(items, 1)])
        written.append(p)
    for n in (1, 2):
        p = Path(child_path(csv_dir, f"benford_{n}digit.csv"))
        write_csv(p, BENFORD_HEADER, benford_rows(res, n))
        written.append(p)
    return written


def write_json(res: Results, out: Path) -> Path:
    p = out / "results.json"
    p.write_text(json.dumps(res.to_dict(), indent=2, default=str), encoding="utf-8")
    return p


def write_xlsx(res: Results, out: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="2A2019")

    def sheet(wb, title: str, header: list[str], rows: list[list[object]], widths: dict[int, int] | None = None):
        ws = wb.create_sheet(title[:31])
        ws.append([guard_cell(h) for h in header])
        for c in ws[1]:
            c.font, c.fill = head_font, head_fill
        for row in rows:
            ws.append([float(c) if hasattr(c, "as_tuple") else guard_cell(c) for c in row])
        ws.freeze_panes = "A2"
        for i, wdt in (widths or {}).items():
            ws.column_dimensions[chr(64 + i)].width = wdt
        return ws

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    lo, hi = res.period()
    ws.append(["Journal entry testing workpaper"])
    ws["A1"].font = Font(bold=True, size=14)
    for label, val in (("Entries", len(res.entries)), ("Lines", res.n_lines), ("Period", f"{lo} to {hi}"),
                       ("Flagged entries", len(res.flagged)), ("Top-N selected", len(res.top))):
        ws.append([label, val])
    ws.append([])
    ws.append(["Test", "Description", "Weight", "Entries hit"])
    for c in ws[ws.max_row]:
        c.font, c.fill = head_font, head_fill
    for t in TESTS:
        ws.append([t.title, t.what, res.cfg.weights[t.id], len(res.hits[t.id])])
    ws.append([])
    for n in (1, 2):
        b = res.benford[n]
        ws.append([f"Benford {n}-digit", f"N={b.n}", f"chi2={b.chi2:.2f} df={b.df} p={b.p_value:.4g}",
                   f"MAD={b.mad:.5f} ({b.conformity})"])
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 60
    ws.column_dimensions["C"].width = 26
    ws.column_dimensions["D"].width = 30

    top = sheet(wb, "Top_N", ENTRY_COLS, [_entry_cells(i, s) for i, s in enumerate(res.top, 1)],
                {2: 12, 5: 19, 9: 14, 11: 36, 13: 90})
    for row in top.iter_rows(min_row=2, min_col=9, max_col=9):
        row[0].number_format = "#,##0.00"
    for row in top.iter_rows(min_row=2, min_col=13, max_col=13):
        row[0].alignment = Alignment(wrap_text=True, vertical="top")
    sheet(wb, "All_flagged", ENTRY_COLS, [_entry_cells(i, s) for i, s in enumerate(res.flagged, 1)])
    for n in (1, 2):
        sheet(wb, f"Benford_{n}digit", BENFORD_HEADER, benford_rows(res, n))
    for t in TESTS:
        sheet(wb, t.id, HIT_HEADER, hit_rows(res, t.id), {1: 12, 3: 12, 4: 14, 5: 14, 6: 90})
    p = out / "workpaper.xlsx"
    wb.save(p)
    return p
