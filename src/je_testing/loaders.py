"""Read general-ledger exports (CSV or xlsx) and an optional chart of accounts."""

from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from je_testing.model import ZERO, Line

ALIASES: dict[str, tuple[str, ...]] = {
    "entry_id": ("entry_id", "je_id", "journal_id", "entry", "document_number"),
    "line": ("line", "line_no", "line_number"),
    "date": ("date", "effective_date", "entry_date", "gl_date"),
    "posted_at": ("posted_at", "posting_timestamp", "posted", "created_at", "entered_at"),
    "user": ("user", "user_id", "posted_by", "created_by"),
    "account": ("account", "account_number", "gl_account"),
    "debit": ("debit", "dr", "debit_amount"),
    "credit": ("credit", "cr", "credit_amount"),
    "description": ("description", "memo", "line_description"),
    "source": ("source", "source_code", "journal_source"),
    "vendor": ("vendor", "vendor_id", "counterparty"),
}
REQUIRED = ("entry_id", "date", "posted_at", "user", "account", "debit", "credit")


class LoadError(ValueError):
    pass


def _norm(h: object) -> str:
    return str(h or "").strip().lstrip("﻿").lower().replace(" ", "_").replace("-", "_")


def _map_header(header: list[object]) -> dict[str, int]:
    normed = [_norm(h) for h in header]
    out: dict[str, int] = {}
    for field_name, names in ALIASES.items():
        for name in names:
            if name in normed:
                out[field_name] = normed.index(name)
                break
    missing = [f for f in REQUIRED if f not in out]
    if missing:
        raise LoadError(f"missing required column(s): {', '.join(missing)}")
    return out


def parse_amount(value: object) -> Decimal:
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value)).quantize(Decimal("0.01"))
    text = str(value).strip().replace(",", "").replace("$", "")
    if not text:
        return ZERO
    neg = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    try:
        amt = Decimal(text)
    except InvalidOperation as exc:
        raise LoadError(f"bad amount {value!r}") from exc
    return -amt if neg else amt


def parse_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise LoadError(f"bad date {value!r} (expected YYYY-MM-DD)") from exc


def parse_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip().replace("T", " ").rstrip("Z")
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise LoadError(f"bad timestamp {value!r} (expected YYYY-MM-DD HH:MM[:SS])") from exc


def _rows(path: Path) -> list[list[object]]:
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - depends on install
            raise LoadError("reading xlsx needs openpyxl: pip install 'je-testing[xlsx]'") from exc
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        finally:
            wb.close()
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [list(r) for r in csv.reader(fh)]


def _text(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def load_gl(path: Path) -> list[Line]:
    rows = _rows(path)
    if not rows:
        raise LoadError(f"{path.name}: empty file")
    cols = _map_header(rows[0])
    lines: list[Line] = []
    counters: dict[str, int] = {}

    def get(row: list[object], name: str) -> object:
        i = cols.get(name)
        return row[i] if i is not None and i < len(row) else None

    for n, row in enumerate(rows[1:], start=2):
        if not any(c not in (None, "") for c in row):
            continue
        try:
            eid = _text(get(row, "entry_id"))
            counters[eid] = counters.get(eid, 0) + 1
            line_no = get(row, "line")
            lines.append(
                Line(
                    entry_id=eid,
                    line=int(float(line_no)) if line_no not in (None, "") else counters[eid],
                    date=parse_date(get(row, "date")),
                    posted_at=parse_datetime(get(row, "posted_at")),
                    user=_text(get(row, "user")),
                    account=_text(get(row, "account")),
                    debit=parse_amount(get(row, "debit")),
                    credit=parse_amount(get(row, "credit")),
                    description=_text(get(row, "description")),
                    source=_text(get(row, "source")).lower(),
                    vendor=_text(get(row, "vendor")),
                )
            )
        except LoadError as exc:
            raise LoadError(f"{path.name} row {n}: {exc}") from exc
    return lines


def load_coa(path: Path) -> dict[str, dict[str, str]]:
    """Chart of accounts: account -> {name, type}. Needs columns account and type."""
    rows = _rows(path)
    if not rows:
        return {}
    header = [_norm(h) for h in rows[0]]
    if "account" not in header or "type" not in header:
        raise LoadError(f"{path.name}: chart of accounts needs 'account' and 'type' columns")
    ia, it = header.index("account"), header.index("type")
    iname = header.index("name") if "name" in header else None
    out = {}
    for row in rows[1:]:
        if len(row) <= max(ia, it) or row[ia] in (None, ""):
            continue
        out[_text(row[ia])] = {
            "name": _text(row[iname]) if iname is not None and iname < len(row) else "",
            "type": _text(row[it]).lower(),
        }
    return out
