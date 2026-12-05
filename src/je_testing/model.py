"""Journal line and entry records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

ZERO = Decimal("0")
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Line:
    entry_id: str
    line: int
    date: date
    posted_at: datetime
    user: str
    account: str
    debit: Decimal
    credit: Decimal
    description: str = ""
    source: str = ""
    vendor: str = ""

    @property
    def amount(self) -> Decimal:
        return self.debit if self.debit else self.credit


@dataclass
class Entry:
    entry_id: str
    lines: list[Line] = field(default_factory=list)

    @property
    def head(self) -> Line:
        return self.lines[0]

    @property
    def date(self) -> date:
        return self.head.date

    @property
    def posted_at(self) -> datetime:
        return self.head.posted_at

    @property
    def user(self) -> str:
        return self.head.user

    @property
    def source(self) -> str:
        return self.head.source

    @property
    def description(self) -> str:
        return self.head.description

    @property
    def vendor(self) -> str:
        return next((ln.vendor for ln in self.lines if ln.vendor), "")

    @property
    def total_debit(self) -> Decimal:
        return sum((ln.debit for ln in self.lines), ZERO)

    @property
    def total_credit(self) -> Decimal:
        return sum((ln.credit for ln in self.lines), ZERO)

    @property
    def amount(self) -> Decimal:
        """Entry size: the larger of total debits and total credits."""
        return max(self.total_debit, self.total_credit)

    @property
    def accounts(self) -> list[str]:
        return sorted({ln.account for ln in self.lines})


def build_entries(lines: list[Line]) -> list[Entry]:
    """Group lines by entry id, keeping first-seen entry order and line order."""
    by_id: dict[str, Entry] = {}
    for ln in lines:
        by_id.setdefault(ln.entry_id, Entry(ln.entry_id)).lines.append(ln)
    for e in by_id.values():
        e.lines.sort(key=lambda x: x.line)
    return list(by_id.values())


def fmt_money(x: Decimal) -> str:
    return f"{x:,.2f}"
