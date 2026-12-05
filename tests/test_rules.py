from datetime import date

from helpers import mk, pair
from je_testing.config import Config, config_from_toml
from je_testing.model import build_entries
from je_testing.rules import (
    Context,
    close_date,
    t_after_close,
    t_after_hours,
    t_backdated,
    t_below_threshold,
    t_benford_spike,
    t_duplicate_exact,
    t_duplicate_near,
    t_holiday,
    t_manual_revenue_cash,
    t_rare_user_account,
    t_round_amount,
    t_seldom_used_account,
    t_split_entries,
    t_unbalanced,
    t_weekend,
)


def ctx(lines, cfg=None, **kw):
    return Context(build_entries(lines), cfg or Config(), **kw)


def test_round_amount():
    lines = (mk("A", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "7500.00"))
             + mk("B", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "4999.00"))
             + mk("C", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "4999.50"))
             + mk("D", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "500.00"))
             + mk("E", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "999.00")))
    hits = t_round_amount(ctx(lines))
    assert set(hits) == {"A", "B"}  # D and E are under min_amount 1000
    assert "multiple of 500" in hits["A"]
    assert "ends in 999" in hits["B"]


def test_calendar_tests_and_system_exclusion():
    cfg = config_from_toml('[calendar]\nholidays = ["2025-07-04"]\n')
    lines = (mk("SAT", "2025-03-07", "2025-03-08 10:00", pair("6200", "2000", "10.00"))
             + mk("HOL", "2025-07-03", "2025-07-04 10:00", pair("6200", "2000", "10.00"))
             + mk("LATE", "2025-03-04", "2025-03-04 22:30", pair("6200", "2000", "10.00"))
             + mk("EARLY", "2025-03-04", "2025-03-04 06:59", pair("6200", "2000", "10.00"))
             + mk("EDGE", "2025-03-04", "2025-03-04 07:00", pair("6200", "2000", "10.00"))
             + mk("SYS", "2025-03-08", "2025-03-08 02:00", pair("6500", "1590", "10.00"), source="system"))
    c = ctx(lines, cfg)
    assert set(t_weekend(c)) == {"SAT"}
    assert set(t_holiday(c)) == {"HOL"}
    assert set(t_after_hours(c)) == {"LATE", "EARLY"}


def test_below_threshold_bounds():
    lines = (mk("IN", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "9500.00"))
             + mk("TOP", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "10000.00"))
             + mk("LOW", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "9499.99"))
             + mk("BIG", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "49999.99")))
    assert set(t_below_threshold(ctx(lines))) == {"IN", "BIG"}


def test_split_entries():
    lines = (mk("S1", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "6000.00"), vendor="V1")
             + mk("S2", "2025-03-03", "2025-03-03 11:00", pair("6200", "2000", "5000.00"), vendor="V1")
             + mk("OTHERDAY", "2025-03-04", "2025-03-04 11:00", pair("6200", "2000", "5000.00"), vendor="V1")
             + mk("OTHERUSER", "2025-03-03", "2025-03-03 11:00", pair("6200", "2000", "5000.00"),
                  vendor="V1", user="u2")
             + mk("SMALL1", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "100.00"), vendor="V2")
             + mk("SMALL2", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "100.00"), vendor="V2"))
    hits = t_split_entries(ctx(lines))
    assert set(hits) == {"S1", "S2"}
    assert "11,000.00" in hits["S1"]


def test_unbalanced():
    lines = (mk("OK", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "10.00"))
             + mk("BAD", "2025-03-03", "2025-03-03 10:00", [("6200", "10.00", "0"), ("2000", "0", "9.99")]))
    assert set(t_unbalanced(ctx(lines))) == {"BAD"}


def test_duplicates_exact_and_near():
    lines = (mk("A", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "123.45"), desc="Inv 1")
             + mk("A2", "2025-03-03", "2025-03-05 10:00", pair("6200", "2000", "123.45"), desc="inv 1 ")
             + mk("N", "2025-03-05", "2025-03-05 10:00", pair("6200", "2000", "123.45"), desc="Inv 2")
             + mk("FAR", "2025-03-20", "2025-03-20 10:00", pair("6200", "2000", "123.45"), desc="Inv 3"))
    c = ctx(lines)
    assert set(t_duplicate_exact(c)) == {"A", "A2"}
    near = t_duplicate_near(c)
    assert set(near) == {"A", "A2", "N"}
    assert "FAR" not in near


def test_rare_pair_and_seldom_used():
    lines = []
    for i in range(30):
        lines += mk(f"E{i}", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", "10.00"), user="ap")
    lines += mk("ODD", "2025-03-03", "2025-03-03 10:00", pair("6950", "2000", "10.00"), user="ap")
    lines += mk("NEWUSER", "2025-03-03", "2025-03-03 10:00", pair("6950", "2000", "10.00"), user="temp")
    c = ctx(lines)
    rare = t_rare_user_account(c)
    assert set(rare) == {"ODD"}  # temp has too few entries to judge
    assert set(t_seldom_used_account(c)) == {"ODD", "NEWUSER"}


def test_rare_pair_uses_history_when_given():
    hist = []
    for i in range(30):
        hist += mk(f"H{i}", "2024-03-03", "2024-03-03 10:00", pair("6950", "2000", "10.00"), user="ap")
    cur = mk("X", "2025-03-03", "2025-03-03 10:00", pair("6950", "2000", "10.00"), user="ap")
    c = ctx(cur, history=build_entries(hist))
    assert t_rare_user_account(c) == {}
    assert t_seldom_used_account(c) == {}


def test_manual_revenue_cash_coa_and_fallback():
    lines = (mk("REV", "2025-03-03", "2025-03-03 10:00", pair("1100", "4010", "50.00"), source="manual")
             + mk("CASH", "2025-03-03", "2025-03-03 10:00", pair("1000", "6900", "50.00"), source="manual")
             + mk("AUTO", "2025-03-03", "2025-03-03 10:00", pair("1100", "4010", "50.00"), source="ar")
             + mk("EXP", "2025-03-03", "2025-03-03 10:00", pair("6900", "2100", "50.00"), source="manual"))
    assert set(t_manual_revenue_cash(ctx(lines))) == {"REV", "CASH"}
    coa = {"1100": {"name": "", "type": "asset"}, "4010": {"name": "", "type": "asset"},
           "1000": {"name": "", "type": "cash"}, "6900": {"name": "", "type": "expense"}}
    assert set(t_manual_revenue_cash(ctx(lines, coa=coa))) == {"CASH"}


def test_after_close_and_backdated():
    cfg = config_from_toml(
        '[period]\nclose_lag_days = 5\nbackdate_days = 30\nclose_dates = {"2025-02" = "2025-03-10"}\n'
    )
    assert close_date(cfg, date(2025, 1, 15)) == date(2025, 2, 5)
    lines = (mk("ONTIME", "2025-01-31", "2025-02-05 10:00", pair("6900", "2100", "1.00"))
             + mk("LATE", "2025-01-31", "2025-02-06 10:00", pair("6900", "2100", "1.00"))
             + mk("FEBOK", "2025-02-28", "2025-03-10 10:00", pair("6900", "2100", "1.00"))
             + mk("BACK", "2025-01-02", "2025-02-02 10:00", pair("6900", "2100", "1.00")))
    c = ctx(lines, cfg)
    assert set(t_after_close(c)) == {"LATE"}
    assert set(t_backdated(c)) == {"BACK"}


def test_benford_spike_flags_entries_in_spike_bin():
    import random

    rng = random.Random(3)
    lines = []
    for i in range(3000):
        amt = f"{10 ** rng.uniform(1, 5):.2f}"
        lines += mk(f"N{i}", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", amt))
    for i in range(80):
        lines += mk(f"P{i}", "2025-03-03", "2025-03-03 10:00", pair("6200", "2000", f"76{i % 10}{i % 7}.00"))
    hits = t_benford_spike(ctx(lines))
    assert all(f"P{i}" in hits for i in range(80))
    assert all("starts with 76" in why for k, why in hits.items() if k.startswith("P"))
