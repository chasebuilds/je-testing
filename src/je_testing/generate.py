"""Synthetic general ledger with planted anomalies and ground-truth labels.

Everything here is made up: a fictional company, role-style user ids (ap_clerk1, gl_acct2)
and vendor codes (VEND-0007). No real companies or people.
"""

from __future__ import annotations

import calendar
import csv
import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from je_testing.model import CENT, Line

COA: list[tuple[str, str, str]] = [
    ("1000", "Operating cash", "cash"),
    ("1010", "Payroll cash", "cash"),
    ("1100", "Accounts receivable", "asset"),
    ("1200", "Inventory", "asset"),
    ("1300", "Prepaid expenses", "asset"),
    ("1500", "Equipment", "asset"),
    ("1590", "Accumulated depreciation", "asset"),
    ("1800", "Other assets", "asset"),
    ("2000", "Accounts payable", "liability"),
    ("2100", "Accrued liabilities", "liability"),
    ("2200", "Payroll liabilities", "liability"),
    ("2500", "Term loan", "liability"),
    ("2900", "Clearing account", "liability"),
    ("3000", "Retained earnings", "equity"),
    ("4000", "Product revenue", "revenue"),
    ("4010", "Service revenue", "revenue"),
    ("5000", "Cost of goods sold", "expense"),
    ("6000", "Salaries", "expense"),
    ("6100", "Rent", "expense"),
    ("6200", "Utilities", "expense"),
    ("6300", "Travel", "expense"),
    ("6400", "Office supplies", "expense"),
    ("6500", "Depreciation", "expense"),
    ("6600", "Professional fees", "expense"),
    ("6700", "Insurance", "expense"),
    ("6800", "Repairs and maintenance", "expense"),
    ("6900", "Miscellaneous expense", "expense"),
    ("6950", "Suspense", "expense"),
    ("7000", "Interest expense", "expense"),
]
DORMANT = ["1800", "2900", "6950"]
AP_EXPENSE = ["5000", "5000", "1200", "6200", "6300", "6400", "6600", "6700", "6800", "6900", "1300"]
ACCRUAL_EXPENSE = ["6200", "6600", "6700", "6800", "6900", "5000"]
AP_USERS = ["ap_clerk1", "ap_clerk2"]
AR_USERS = ["ar_clerk1", "ar_clerk2"]
GL_USERS = ["gl_acct1", "gl_acct2"]
VENDORS = [f"VEND-{i:04d}" for i in range(1, 26)]

# US federal holiday dates that fall on weekdays in 2025, used as the default holiday list.
HOLIDAYS_2025 = ["2025-01-01", "2025-01-20", "2025-02-17", "2025-05-26", "2025-06-19", "2025-07-04",
                 "2025-09-01", "2025-10-13", "2025-11-11", "2025-11-27", "2025-12-25"]

PLANT_COUNTS = {
    "round": 8, "weekend": 6, "holiday": 4, "after_hours": 6, "below_threshold": 8, "split": 4,
    "unbalanced": 3, "duplicate_exact": 4, "duplicate_near": 4, "rare_user_account": 5,
    "manual_revenue_cash": 5, "after_close": 5, "backdated": 5, "seldom_used": 4, "benford": 30,
}
KINDS = list(PLANT_COUNTS)


@dataclass
class Draft:
    eff: date
    posted: datetime
    user: str
    source: str
    description: str
    legs: list[tuple[str, Decimal, Decimal]]
    vendor: str = ""
    labels: set[str] = field(default_factory=set)
    entry_id: str = ""


class Gen:
    def __init__(self, seed: int, year: int):
        self.rng = random.Random(seed)
        self.year = year
        self.holidays = {date.fromisoformat(h) for h in HOLIDAYS_2025} if year == 2025 else set()
        start = date(year, 1, 1)
        days = [start + timedelta(days=i) for i in range(366)]
        self.days = [d for d in days if d.year == year]
        self.bdays = [d for d in self.days if self.is_bday(d)]
        self.inv = 1000

    def is_bday(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def next_bday(self, d: date) -> date:
        while not self.is_bday(d):
            d += timedelta(days=1)
        return d

    def money(self, lo: float, hi: float) -> Decimal:
        v = math.exp(self.rng.uniform(math.log(lo), math.log(hi)))
        return Decimal(str(v)).quantize(CENT)

    def work_time(self, d: date) -> datetime:
        return datetime.combine(d, time(self.rng.randint(8, 17), self.rng.randint(0, 59), self.rng.randint(0, 59)))

    def post_after(self, eff: date, max_lag: int = 2) -> datetime:
        return self.work_time(self.next_bday(eff + timedelta(days=self.rng.randint(0, max_lag))))

    def invoice_no(self) -> int:
        self.inv += self.rng.randint(1, 7)
        return self.inv

    def ap_invoice(self, eff: date, amount: Decimal | None = None, user: str | None = None,
                   vendor: str | None = None, account: str | None = None) -> Draft:
        amount = amount if amount is not None else self.money(80, 60000)
        vendor = vendor or self.rng.choice(VENDORS)
        account = account or self.rng.choice(AP_EXPENSE)
        return Draft(eff, self.post_after(eff), user or self.rng.choice(AP_USERS), "ap",
                     f"Invoice {self.invoice_no()} {vendor}", [(account, amount, Decimal(0)),
                                                              ("2000", Decimal(0), amount)], vendor)


def _month_end(y: int, m: int) -> date:
    return date(y, m, calendar.monthrange(y, m)[1])


def normal_population(g: Gen) -> list[Draft]:
    r = g.rng
    out: list[Draft] = []
    depr = g.money(6000, 9000)
    for d in g.bdays:
        for _ in range(r.randint(2, 4)):
            out.append(g.ap_invoice(d))
        for _ in range(r.randint(1, 3)):
            amt, v = g.money(80, 60000), r.choice(VENDORS)
            out.append(Draft(d, g.post_after(d, 1), r.choice(AP_USERS), "ap", f"Payment run {v}",
                             [("2000", amt, Decimal(0)), ("1000", Decimal(0), amt)], v))
        for _ in range(r.randint(1, 3)):
            amt = g.money(150, 80000)
            out.append(Draft(d, g.post_after(d), r.choice(AR_USERS), "ar", f"Customer invoice C-{r.randint(100, 999)}",
                             [("1100", amt, Decimal(0)), (r.choice(["4000", "4000", "4010"]), Decimal(0), amt)]))
        for _ in range(r.randint(1, 3)):
            amt = g.money(150, 80000)
            desc = f"Customer receipt C-{r.randint(100, 999)}"
            out.append(Draft(d, g.post_after(d, 1), r.choice(AR_USERS), "ar", desc,
                             [("1000", amt, Decimal(0)), ("1100", Decimal(0), amt)]))
    for m in range(1, 13):
        first = g.next_bday(date(g.year, m, 1))
        me = _month_end(g.year, m)
        rent = Decimal("12500.00")
        out.append(Draft(first, g.work_time(first), "ap_clerk1", "ap", f"Rent {first:%b %Y}",
                         [("6100", rent, Decimal(0)), ("1000", Decimal(0), rent)], "VEND-0001"))
        out.append(Draft(me, datetime.combine(me, time(2, 15)), "batch", "system", f"Depreciation {me:%b %Y}",
                         [("6500", depr, Decimal(0)), ("1590", Decimal(0), depr)]))
        interest = g.money(2000, 2600)
        out.append(Draft(me, g.post_after(me, 0), "gl_acct2", "bank", f"Loan interest {me:%b %Y}",
                         [("7000", interest, Decimal(0)), ("1000", Decimal(0), interest)]))
        for pay_day in (date(g.year, m, 15), me):
            pd = pay_day
            while not g.is_bday(pd):
                pd -= timedelta(days=1)
            gross = g.money(180000, 210000)
            net = (gross * Decimal("0.72")).quantize(CENT)
            out.append(Draft(pd, g.work_time(pd), "payroll_sys", "payroll", f"Payroll {pd}",
                             [("6000", gross, Decimal(0)), ("1010", Decimal(0), net),
                              ("2200", Decimal(0), gross - net)]))
        close_window = [d for d in (me + timedelta(days=i) for i in range(1, 6)) if g.is_bday(d)] or [
            g.next_bday(me + timedelta(days=1))]
        for _ in range(r.randint(3, 6)):
            amt, acct = g.money(500, 40000), r.choice(ACCRUAL_EXPENSE)
            post = g.work_time(r.choice(close_window))
            out.append(Draft(me, post, r.choice(GL_USERS), "manual", f"Accrual {acct} {me:%b %Y}",
                             [(acct, amt, Decimal(0)), ("2100", Decimal(0), amt)]))
            if m < 12:
                nf = g.next_bday(date(g.year, m + 1, 1))
                out.append(Draft(nf, g.work_time(nf), "batch", "system", f"Reverse accrual {acct} {me:%b %Y}",
                                 [("2100", amt, Decimal(0)), (acct, Decimal(0), amt)]))
    for _ in range(3):
        d = r.choice(g.bdays)
        amt = g.money(300, 5000)
        out.append(Draft(d, g.post_after(d), "gl_acct1", "manual", "Credit memo approved by controller",
                         [("4000", amt, Decimal(0)), ("1100", Decimal(0), amt)]))
    for _ in range(6):
        d = r.choice(g.bdays)
        amt = g.money(1000, 20000)
        out.append(Draft(d, g.post_after(d), "controller", "manual", "Reclass prepaid",
                         [("1300", amt, Decimal(0)), ("6700", Decimal(0), amt)]))
    return out


def plant(g: Gen, normal: list[Draft]) -> list[Draft]:
    r = g.rng
    out: list[Draft] = []
    mid_bdays = [d for d in g.bdays if 3 <= d.day <= 24]

    def add(d: Draft, kind: str) -> Draft:
        d.labels.add(kind)
        out.append(d)
        return d

    for _ in range(PLANT_COUNTS["round"]):
        d = r.choice(mid_bdays)
        amt = Decimal(r.choice([2000, 3000, 6000, 7500, 15000, 25000, 35000, 2999, 6999, 14999]))
        add(Draft(d, g.post_after(d), r.choice(GL_USERS), "manual", "Accrual adjustment",
                  [(r.choice(ACCRUAL_EXPENSE), amt, Decimal(0)), ("2100", Decimal(0), amt)]), "round")

    weekends = [d for d in g.days if d.weekday() >= 5 and 3 <= d.day <= 24]
    for _ in range(PLANT_COUNTS["weekend"]):
        wd = r.choice(weekends)
        dr = g.ap_invoice(wd - timedelta(days=wd.weekday() - 4))
        dr.posted = datetime.combine(wd, time(r.randint(9, 16), r.randint(0, 59)))
        add(dr, "weekend")

    weekday_hols = sorted(h for h in g.holidays if h.weekday() < 5 and h.day <= 26)
    for h in r.sample(weekday_hols, min(PLANT_COUNTS["holiday"], len(weekday_hols))):
        dr = g.ap_invoice(h - timedelta(days=1))
        dr.posted = datetime.combine(h, time(r.randint(9, 16), r.randint(0, 59)))
        add(dr, "holiday")

    for _ in range(PLANT_COUNTS["after_hours"]):
        d = r.choice(mid_bdays)
        dr = g.ap_invoice(d)
        hour = r.choice([21, 22, 23, 0, 1, 3, 4, 5])
        dr.posted = datetime.combine(g.next_bday(d) if hour >= 21 else g.next_bday(d + timedelta(days=1)),
                                     time(hour, r.randint(0, 59)))
        add(dr, "after_hours")

    for i in range(PLANT_COUNTS["below_threshold"]):
        top = 50000 if i == 0 else 10000
        amt = Decimal(str(r.uniform(top * 0.952, top - 0.5))).quantize(CENT)
        add(g.ap_invoice(r.choice(mid_bdays), amount=amt), "below_threshold")

    for _ in range(PLANT_COUNTS["split"]):
        d, user, vendor = r.choice(mid_bdays), r.choice(AP_USERS), r.choice(VENDORS)
        k = r.choice([2, 3])
        while True:
            amts = [Decimal(str(r.uniform(4000, 9300))).quantize(CENT) for _ in range(k)]
            if sum(amts) >= 10000:
                break
        posted = g.work_time(d)
        for a in amts:
            dr = g.ap_invoice(d, amount=a, user=user, vendor=vendor)
            dr.posted = posted + timedelta(minutes=r.randint(1, 50))
            add(dr, "split")

    for _ in range(PLANT_COUNTS["unbalanced"]):
        d = r.choice(mid_bdays)
        amt = g.money(500, 20000)
        off = Decimal(str(r.choice([0.1, 1, 9, 90, 450]))).quantize(CENT)
        add(Draft(d, g.post_after(d), r.choice(GL_USERS), "manual", "Accrual true-up",
                  [(r.choice(ACCRUAL_EXPENSE), amt, Decimal(0)), ("2100", Decimal(0), amt - off)]), "unbalanced")

    ap_normal = [x for x in normal if x.source == "ap" and x.description.startswith("Invoice") and 3 <= x.eff.day <= 22]
    picks = r.sample(ap_normal, PLANT_COUNTS["duplicate_exact"] + PLANT_COUNTS["duplicate_near"])
    for orig in picks[: PLANT_COUNTS["duplicate_exact"]]:
        orig.labels.add("duplicate_exact")
        add(Draft(orig.eff, g.work_time(g.next_bday(orig.posted.date() + timedelta(days=2))), orig.user, "ap",
                  orig.description, list(orig.legs), orig.vendor), "duplicate_exact")
    for orig in picks[PLANT_COUNTS["duplicate_exact"]:]:
        orig.labels.add("duplicate_near")
        eff = g.next_bday(orig.eff + timedelta(days=r.randint(1, 2)))
        if (eff - orig.eff).days > 3:
            eff = orig.eff + timedelta(days=1)
        dr = Draft(eff, g.work_time(g.next_bday(max(eff, orig.posted.date() + timedelta(days=1)))), orig.user,
                   "ap", f"Invoice {g.invoice_no()} {orig.vendor}", list(orig.legs), orig.vendor)
        add(dr, "duplicate_near")

    # AR clerks never post vendor invoices; each plant uses a distinct (user, expense account) pair.
    pairs = r.sample([(u, a) for u in AR_USERS for a in ("6200", "6300", "6400", "6600", "6700", "6800")],
                     PLANT_COUNTS["rare_user_account"])
    for user, acct in pairs:
        add(g.ap_invoice(r.choice(mid_bdays), user=user, account=acct), "rare_user_account")

    for i in range(PLANT_COUNTS["manual_revenue_cash"]):
        d = r.choice(mid_bdays)
        amt = g.money(1000, 30000)
        legs = ([("1100", amt, Decimal(0)), ("4010", Decimal(0), amt)] if i % 2 == 0
                else [("1000", amt, Decimal(0)), ("6900", Decimal(0), amt)])
        add(Draft(d, g.post_after(d), r.choice(GL_USERS), "manual", "Adjustment per review", legs),
            "manual_revenue_cash")

    for _ in range(PLANT_COUNTS["after_close"]):
        m = r.randint(1, 11)
        eff = g.next_bday(date(g.year, m, r.randint(20, 24)))
        post = g.next_bday(_month_end(g.year, m) + timedelta(days=r.randint(9, 14)))
        amt = g.money(800, 30000)
        add(Draft(eff, g.work_time(post), r.choice(GL_USERS), "manual", "Late accrual",
                  [(r.choice(ACCRUAL_EXPENSE), amt, Decimal(0)), ("2100", Decimal(0), amt)]), "after_close")

    for _ in range(PLANT_COUNTS["backdated"]):
        post = r.choice([d for d in mid_bdays if d.month >= 4])
        eff = g.next_bday(post - timedelta(days=r.randint(45, 90)))
        dr = g.ap_invoice(eff)
        dr.posted = g.work_time(post)
        add(dr, "backdated")

    seldom = [DORMANT[i % len(DORMANT)] for i in range(PLANT_COUNTS["seldom_used"])]
    for acct in seldom:
        d = r.choice(mid_bdays)
        amt = g.money(500, 25000)
        add(Draft(d, g.post_after(d), r.choice(GL_USERS), "manual", "Reclass",
                  [(acct, amt, Decimal(0)), ("2100", Decimal(0), amt)]), "seldom_used")

    for _ in range(PLANT_COUNTS["benford"]):
        amt = Decimal(str(r.uniform(7600, 7699.99))).quantize(CENT)
        add(g.ap_invoice(r.choice(mid_bdays), amount=amt), "benford")
    return out


def generate(seed: int = 1, year: int = 2025) -> tuple[list[Line], dict[str, set[str]]]:
    """Return GL lines and {entry_id: planted labels} for anomalous entries."""
    g = Gen(seed, year)
    normal = normal_population(g)
    drafts = normal + plant(g, normal)
    drafts.sort(key=lambda d: (d.posted, d.description))
    lines: list[Line] = []
    labels: dict[str, set[str]] = {}
    for n, d in enumerate(drafts, 1):
        d.entry_id = f"JE{n:06d}"
        if d.labels:
            labels[d.entry_id] = set(d.labels)
        for i, (acct, dr, cr) in enumerate(d.legs, 1):
            lines.append(Line(d.entry_id, i, d.eff, d.posted, d.user, acct, dr, cr, d.description, d.source,
                              d.vendor))
    return lines, labels


def config_toml(year: int = 2025) -> str:
    hol = ", ".join(f'"{h}"' for h in HOLIDAYS_2025) if year == 2025 else ""
    return f"""# je-testing settings for the synthetic ledger
[general]
top_n = 25

[round]
multiples = [1000, 500]
endings = ["000", "999"]
min_amount = 1000

[calendar]
holidays = [{hol}]
business_start = "07:00"
business_end = "19:00"
exclude_sources = ["system"]

[thresholds]
approval = [10000, 50000]
below_pct = 0.05

[duplicates]
near_days = 3

[unusual]
rare_pair_max = 2
min_user_entries = 30
seldom_max_entries = 3

[sensitive]
manual_sources = ["manual"]
account_types = ["revenue", "cash"]

[period]
close_lag_days = 5
backdate_days = 30

[benford]
min_amount = 10
spike_z = 3.0

[weights]
unbalanced = 5
split_entries = 4
duplicate_exact = 4
below_threshold = 3
rare_user_account = 3
manual_revenue_cash = 3
after_close = 3
backdated = 3
weekend = 2
holiday = 2
after_hours = 2
duplicate_near = 2
seldom_used_account = 2
round_amount = 1
benford_spike = 1
"""


GL_HEADER = ["entry_id", "line", "date", "posted_at", "user", "account", "debit", "credit", "description",
             "source", "vendor"]


def write_dataset(out: Path, seed: int = 1, year: int = 2025) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    lines, labels = generate(seed, year)
    paths = {k: out / f for k, f in (("gl", "gl.csv"), ("coa", "coa.csv"), ("config", "config.toml"),
                                      ("labels", "labels.csv"))}
    with open(paths["gl"], "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(GL_HEADER)
        for ln in lines:
            w.writerow([ln.entry_id, ln.line, ln.date.isoformat(), ln.posted_at.isoformat(sep=" "), ln.user,
                        ln.account, f"{ln.debit:.2f}", f"{ln.credit:.2f}", ln.description, ln.source, ln.vendor])
    with open(paths["coa"], "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["account", "name", "type"])
        w.writerows(COA)
    paths["config"].write_text(config_toml(year), encoding="utf-8")
    with open(paths["labels"], "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["entry_id", "label"])
        for eid in sorted(labels):
            for lab in sorted(labels[eid]):
                w.writerow([eid, lab])
    return paths


def read_labels(path: Path) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            out.setdefault(row["entry_id"], set()).add(row["label"])
    return out
