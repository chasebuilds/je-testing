from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from je_testing.model import Line


def mk(eid: str, eff: str, posted: str, legs: list[tuple[str, str, str]], user: str = "u1", source: str = "ap",
       vendor: str = "", desc: str = "") -> list[Line]:
    """Build lines for one entry. legs: (account, debit, credit) as strings."""
    d = date.fromisoformat(eff)
    p = datetime.fromisoformat(posted)
    return [Line(eid, i, d, p, user, acct, Decimal(dr), Decimal(cr), desc or f"desc {eid}", source, vendor)
            for i, (acct, dr, cr) in enumerate(legs, 1)]


def pair(acct_dr: str, acct_cr: str, amt: str) -> list[tuple[str, str, str]]:
    return [(acct_dr, amt, "0"), (acct_cr, "0", amt)]
