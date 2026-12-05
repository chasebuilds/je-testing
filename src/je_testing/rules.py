"""Entry-level journal entry tests. Each test returns {entry_id: reason}."""

from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from je_testing.benford import BenfordResult, benford_test, leading_digits
from je_testing.config import Config
from je_testing.model import Entry, fmt_money

Hits = dict[str, str]


@dataclass
class Context:
    entries: list[Entry]
    cfg: Config
    coa: dict[str, dict[str, str]] = field(default_factory=dict)
    history: list[Entry] | None = None
    benford: dict[int, BenfordResult] = field(default_factory=dict)

    @property
    def baseline(self) -> list[Entry]:
        """Population used for 'rare' and 'seldom' counts: prior history when given, else this period."""
        return self.history if self.history is not None else self.entries


def benford_amounts(entries: list[Entry], min_amount: float) -> list[Decimal]:
    """Debit-side line amounts at or above min_amount (each economic amount counted once)."""
    floor = Decimal(str(min_amount))
    return [ln.debit for e in entries for ln in e.lines if abs(ln.debit) >= floor]


def run_benford(ctx: Context) -> None:
    amounts = benford_amounts(ctx.entries, ctx.cfg.benford.min_amount)
    ctx.benford = {n: benford_test(amounts, n, ctx.cfg.benford.spike_z) for n in (1, 2)}


def _calendar_scope(ctx: Context) -> list[Entry]:
    skip = {s.lower() for s in ctx.cfg.calendar.exclude_sources}
    return [e for e in ctx.entries if e.source not in skip]


def t_round_amount(ctx: Context) -> Hits:
    c = ctx.cfg.round
    floor = Decimal(str(c.min_amount))
    out: Hits = {}
    for e in ctx.entries:
        amt = e.amount
        if amt < floor:
            continue
        mult = next((m for m in sorted(c.multiples, reverse=True) if m and amt % Decimal(m) == 0), None)
        if mult:
            out[e.entry_id] = f"amount {fmt_money(amt)} is a multiple of {mult:,}"
            continue
        if amt == amt.to_integral_value():
            digits = str(int(amt))
            end = next((x for x in c.endings if len(digits) > len(x) and digits.endswith(x)), None)
            if end:
                out[e.entry_id] = f"amount {fmt_money(amt)} ends in {end}"
    return out


def t_weekend(ctx: Context) -> Hits:
    return {
        e.entry_id: f"posted on a {e.posted_at:%A} ({e.posted_at:%Y-%m-%d})"
        for e in _calendar_scope(ctx)
        if e.posted_at.weekday() >= 5
    }


def t_holiday(ctx: Context) -> Hits:
    hol = ctx.cfg.calendar.holiday_dates()
    return {
        e.entry_id: f"posted on listed holiday {e.posted_at.date()}"
        for e in _calendar_scope(ctx)
        if e.posted_at.date() in hol
    }


def t_after_hours(ctx: Context) -> Hits:
    start, end = ctx.cfg.calendar.start(), ctx.cfg.calendar.end()
    out: Hits = {}
    for e in _calendar_scope(ctx):
        t = e.posted_at.time()
        if t < start or t >= end:
            out[e.entry_id] = f"posted at {t:%H:%M}, outside {start:%H:%M}-{end:%H:%M}"
    return out


def t_below_threshold(ctx: Context) -> Hits:
    c = ctx.cfg.thresholds
    out: Hits = {}
    for e in ctx.entries:
        for t in sorted(c.approval):
            top = Decimal(str(t))
            if top * (1 - Decimal(str(c.below_pct))) <= e.amount < top:
                out[e.entry_id] = (
                    f"amount {fmt_money(e.amount)} is within {c.below_pct:.0%} below the {t:,.0f} approval limit"
                )
                break
    return out


def t_split_entries(ctx: Context) -> Hits:
    groups: dict[tuple[str, str, date], list[Entry]] = defaultdict(list)
    for e in ctx.entries:
        if e.vendor:
            groups[(e.user, e.vendor, e.posted_at.date())].append(e)
    out: Hits = {}
    for (user, vendor, day), members in groups.items():
        if len(members) < 2:
            continue
        for t in sorted(ctx.cfg.thresholds.approval, reverse=True):
            top = Decimal(str(t))
            under = [m for m in members if m.amount < top]
            total = sum((m.amount for m in under), Decimal(0))
            if len(under) >= 2 and total >= top:
                for m in under:
                    out.setdefault(
                        m.entry_id,
                        f"{len(under)} entries by {user} to {vendor} on {day} total {fmt_money(total)}, "
                        f"each under the {t:,.0f} limit",
                    )
                break
    return out


def t_unbalanced(ctx: Context) -> Hits:
    return {
        e.entry_id: f"debits {fmt_money(e.total_debit)} vs credits {fmt_money(e.total_credit)}"
        for e in ctx.entries
        if abs(e.total_debit - e.total_credit) > Decimal("0.005")
    }


def _exact_key(e: Entry) -> tuple:
    return (e.date, e.description.strip().lower(), tuple(sorted((ln.account, ln.debit, ln.credit) for ln in e.lines)))


def t_duplicate_exact(ctx: Context) -> Hits:
    groups: dict[tuple, list[str]] = defaultdict(list)
    for e in ctx.entries:
        groups[_exact_key(e)].append(e.entry_id)
    out: Hits = {}
    for ids in groups.values():
        if len(ids) > 1:
            for i in ids:
                out[i] = "same date, description, accounts and amounts as " + ", ".join(x for x in ids if x != i)
    return out


def t_duplicate_near(ctx: Context) -> Hits:
    days = ctx.cfg.duplicates.near_days
    exact = {e.entry_id: _exact_key(e) for e in ctx.entries}
    buckets: dict[tuple[str, str, Decimal], list[tuple[date, str]]] = defaultdict(list)
    for e in ctx.entries:
        for ln in e.lines:
            side = "dr" if ln.debit else "cr"
            if ln.amount:
                buckets[(ln.account, side, ln.amount)].append((e.date, e.entry_id))
    out: Hits = {}
    for (account, side, amount), items in buckets.items():
        items = sorted(set(items))
        for i, (d1, id1) in enumerate(items):
            for d2, id2 in items[i + 1 :]:
                if (d2 - d1).days > days:
                    break
                if id1 == id2 or exact[id1] == exact[id2]:
                    continue
                msg = f"same {side} {fmt_money(amount)} to {account} within {(d2 - d1).days} day(s) of "
                out.setdefault(id1, msg + id2)
                out.setdefault(id2, msg + id1)
    return out


def t_rare_user_account(ctx: Context) -> Hits:
    c = ctx.cfg.unusual
    pair_n: Counter[tuple[str, str]] = Counter()
    user_n: Counter[str] = Counter()
    for e in ctx.baseline:
        user_n[e.user] += 1
        for acct in set(e.accounts):
            pair_n[(e.user, acct)] += 1
    out: Hits = {}
    for e in ctx.entries:
        if user_n[e.user] < c.min_user_entries:
            continue
        rare = [a for a in e.accounts if pair_n[(e.user, a)] <= c.rare_pair_max]
        if rare:
            out[e.entry_id] = "; ".join(
                f"{e.user} posted to {a} in {pair_n[(e.user, a)]} of {user_n[e.user]} entries" for a in rare
            )
    return out


def account_type(ctx: Context, account: str) -> str:
    if account in ctx.coa:
        return ctx.coa[account]["type"]
    s = ctx.cfg.sensitive
    if any(account.startswith(p) for p in s.cash_prefixes):
        return "cash"
    if any(account.startswith(p) for p in s.revenue_prefixes):
        return "revenue"
    return ""


def t_manual_revenue_cash(ctx: Context) -> Hits:
    s = ctx.cfg.sensitive
    manual = {x.lower() for x in s.manual_sources}
    types = {x.lower() for x in s.account_types}
    out: Hits = {}
    for e in ctx.entries:
        if e.source not in manual:
            continue
        hit = [f"{a} ({account_type(ctx, a)})" for a in e.accounts if account_type(ctx, a) in types]
        if hit:
            out[e.entry_id] = f"{e.source} entry touches " + ", ".join(hit)
    return out


def close_date(cfg: Config, d: date) -> date:
    key = f"{d.year:04d}-{d.month:02d}"
    if key in cfg.period.close_dates:
        return date.fromisoformat(cfg.period.close_dates[key])
    month_end = date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])
    return month_end + timedelta(days=cfg.period.close_lag_days)


def t_after_close(ctx: Context) -> Hits:
    out: Hits = {}
    for e in ctx.entries:
        close = close_date(ctx.cfg, e.date)
        if e.posted_at.date() > close:
            out[e.entry_id] = f"period {e.date:%Y-%m} closed {close}, posted {e.posted_at.date()}"
    return out


def t_backdated(ctx: Context) -> Hits:
    limit = ctx.cfg.period.backdate_days
    out: Hits = {}
    for e in ctx.entries:
        gap = (e.posted_at.date() - e.date).days
        if gap > limit:
            out[e.entry_id] = f"effective {e.date}, posted {gap} days later"
    return out


def t_seldom_used_account(ctx: Context) -> Hits:
    used: Counter[str] = Counter()
    for e in ctx.baseline:
        used.update(set(e.accounts))
    cap = ctx.cfg.unusual.seldom_max_entries
    out: Hits = {}
    for e in ctx.entries:
        rare = [a for a in e.accounts if used[a] <= cap]
        if rare:
            out[e.entry_id] = "; ".join(f"account {a} used in {used[a]} entries" for a in rare)
    return out


def t_benford_spike(ctx: Context) -> Hits:
    if not ctx.benford:
        run_benford(ctx)
    res = ctx.benford[2]
    spikes = set(res.spikes)
    if not spikes:
        return {}
    z = {r["digits"]: r["z"] for r in res.rows}
    floor = Decimal(str(ctx.cfg.benford.min_amount))
    out: Hits = {}
    for e in ctx.entries:
        for ln in e.lines:
            if ln.debit >= floor and (d := leading_digits(ln.debit, 2)) in spikes:
                out[e.entry_id] = (
                    f"debit {fmt_money(ln.debit)} starts with {d}, an over-represented pair (z={z[d]:.1f})"
                )
                break
    return out


@dataclass(frozen=True)
class TestDef:
    id: str
    title: str
    what: str
    func: Callable[[Context], Hits]


TESTS: list[TestDef] = [
    TestDef("unbalanced", "Unbalanced entries", "Total debits differ from total credits.", t_unbalanced),
    TestDef("split_entries", "Split entries", "Same user, vendor and day; each under a limit, together over it.",
            t_split_entries),
    TestDef("duplicate_exact", "Exact duplicates", "Same date, description, accounts and amounts.",
            t_duplicate_exact),
    TestDef("below_threshold", "Just below approval limit", "Amount within a set percent under an approval limit.",
            t_below_threshold),
    TestDef("rare_user_account", "Unusual user/account pair",
            "User rarely or never posts to this account in the baseline.", t_rare_user_account),
    TestDef("manual_revenue_cash", "Manual entry to revenue or cash",
            "Manual-source entry touches a revenue or cash account.", t_manual_revenue_cash),
    TestDef("after_close", "Posted after period close", "Posting date is after the close date of its period.",
            t_after_close),
    TestDef("backdated", "Backdated", "Posting date is far after the effective date.", t_backdated),
    TestDef("weekend", "Weekend posting", "Posted on a Saturday or Sunday.", t_weekend),
    TestDef("holiday", "Holiday posting", "Posted on a listed holiday.", t_holiday),
    TestDef("after_hours", "After-hours posting", "Posted outside business hours.", t_after_hours),
    TestDef("duplicate_near", "Near duplicates", "Same account, side and amount within N days.", t_duplicate_near),
    TestDef("seldom_used_account", "Seldom-used account", "Account appears in very few entries.",
            t_seldom_used_account),
    TestDef("round_amount", "Round amount", "Multiple of a round number or a suspicious ending.", t_round_amount),
    TestDef("benford_spike", "Benford first-two-digit spike",
            "Debit starts with a digit pair the population over-uses.", t_benford_spike),
]
TEST_IDS = [t.id for t in TESTS]


def run_tests(ctx: Context) -> dict[str, Hits]:
    run_benford(ctx)
    return {t.id: t.func(ctx) for t in TESTS}
