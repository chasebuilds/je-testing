"""Benford first-digit and first-two-digit tests: chi-square, MAD and per-digit z."""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

# Nigrini's mean absolute deviation conformity bands (upper bounds, inclusive of the lower band).
MAD_BANDS: dict[int, list[tuple[float, str]]] = {
    1: [(0.006, "close conformity"), (0.012, "acceptable conformity"), (0.015, "marginally acceptable")],
    2: [(0.0012, "close conformity"), (0.0018, "acceptable conformity"), (0.0022, "marginally acceptable")],
}
NONCONFORMITY = "nonconformity"


def leading_digits(amount: Decimal, n: int) -> int | None:
    """First n significant digits of |amount| as an int, or None for zero."""
    a = abs(amount)
    if a == 0:
        return None
    digits = "".join(map(str, a.as_tuple().digits)).lstrip("0")
    if not digits:
        return None
    return int(digits[:n].ljust(n, "0"))


def expected_props(n: int) -> dict[int, float]:
    lo, hi = 10 ** (n - 1), 10**n
    return {d: math.log10(1 + 1 / d) for d in range(lo, hi)}


def _gammainc_lower_series(a: float, x: float) -> float:
    term = total = 1.0 / a
    ap = a
    for _ in range(10000):
        ap += 1
        term *= x / ap
        total += term
        if abs(term) < abs(total) * 1e-15:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gammainc_upper_cf(a: float, x: float) -> float:
    # Modified Lentz continued fraction for Q(a, x).
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return h * math.exp(-x + a * math.log(x) - math.lgamma(a))


def chi2_sf(x: float, df: int) -> float:
    """Upper tail P(X >= x) for a chi-square with df degrees of freedom."""
    if x <= 0:
        return 1.0
    a, half = df / 2.0, x / 2.0
    if half < a + 1:
        return max(0.0, 1.0 - _gammainc_lower_series(a, half))
    return _gammainc_upper_cf(a, half)


def z_stat(observed_prop: float, expected_prop: float, n: int) -> float:
    """Proportion z with the 1/(2N) continuity correction, applied only when smaller than the gap."""
    diff = abs(observed_prop - expected_prop)
    cc = 1 / (2 * n)
    if cc < diff:
        diff -= cc
    return diff / math.sqrt(expected_prop * (1 - expected_prop) / n)


def mad_conformity(mad: float, n_digits: int) -> str:
    for upper, label in MAD_BANDS[n_digits]:
        if mad <= upper:
            return label
    return NONCONFORMITY


@dataclass
class BenfordResult:
    n_digits: int
    n: int
    rows: list[dict]
    chi2: float
    df: int
    p_value: float
    mad: float
    conformity: str
    spikes: list[int]

    def to_dict(self) -> dict:
        return {
            "n_digits": self.n_digits,
            "n": self.n,
            "chi2": self.chi2,
            "df": self.df,
            "p_value": self.p_value,
            "mad": self.mad,
            "conformity": self.conformity,
            "spikes": self.spikes,
            "rows": self.rows,
        }


def benford_test(amounts: list[Decimal], n_digits: int, spike_z: float = 3.0) -> BenfordResult:
    exp = expected_props(n_digits)
    counts = dict.fromkeys(exp, 0)
    for amt in amounts:
        d = leading_digits(amt, n_digits)
        if d in counts:
            counts[d] += 1
    n = sum(counts.values())
    rows, chi2, abs_dev = [], 0.0, 0.0
    for d, pe in exp.items():
        obs = counts[d]
        po = obs / n if n else 0.0
        e_count = pe * n
        if n:
            chi2 += (obs - e_count) ** 2 / e_count
        abs_dev += abs(po - pe)
        z = z_stat(po, pe, n) if n else 0.0
        rows.append({"digits": d, "count": obs, "observed": po, "expected": pe, "expected_count": e_count, "z": z})
    mad = abs_dev / len(exp)
    df = len(exp) - 1
    spikes = [r["digits"] for r in rows if r["z"] > spike_z and r["observed"] > r["expected"]]
    return BenfordResult(
        n_digits=n_digits,
        n=n,
        rows=rows,
        chi2=chi2,
        df=df,
        p_value=chi2_sf(chi2, df) if n else 1.0,
        mad=mad,
        conformity=mad_conformity(mad, n_digits) if n else "no data",
        spikes=spikes,
    )
