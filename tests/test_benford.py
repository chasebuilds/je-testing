import math
from decimal import Decimal

import pytest

from je_testing.benford import (
    MAD_BANDS,
    benford_test,
    chi2_sf,
    expected_props,
    leading_digits,
    mad_conformity,
    z_stat,
)

scipy_stats = pytest.importorskip("scipy.stats")


@pytest.mark.parametrize(
    ("amount", "n", "want"),
    [("123.45", 1, 1), ("123.45", 2, 12), ("0.0567", 2, 56), ("9", 2, 90), ("1E+3", 2, 10),
     ("-4521.00", 2, 45), ("0", 1, None), ("100.00", 2, 10), ("0.05", 1, 5)],
)
def test_leading_digits(amount, n, want):
    assert leading_digits(Decimal(amount), n) == want


def test_expected_props_sum_to_one():
    for n in (1, 2):
        assert math.isclose(sum(expected_props(n).values()), 1.0, rel_tol=1e-12)
    assert math.isclose(expected_props(1)[1], 0.30103, abs_tol=1e-5)
    assert math.isclose(expected_props(2)[10], 0.041393, abs_tol=1e-6)


@pytest.mark.parametrize("df", [1, 2, 8, 89])
@pytest.mark.parametrize("x", [0.01, 0.5, 3.0, 8.0, 15.5, 60.0, 89.0, 120.0, 400.0])
def test_chi2_sf_matches_scipy(x, df):
    assert math.isclose(chi2_sf(x, df), scipy_stats.chi2.sf(x, df), rel_tol=1e-9, abs_tol=1e-300)


def test_chi2_statistic_matches_scipy():
    amounts = [Decimal(str(v)) for v in (1.5, 19, 2.2, 250, 3, 3.3, 47, 5, 61, 7, 8.8, 9, 1, 1, 2)]
    res = benford_test(amounts, 1)
    obs = [r["count"] for r in res.rows]
    exp = [r["expected_count"] for r in res.rows]
    stat, p = scipy_stats.chisquare(obs, exp)
    assert math.isclose(res.chi2, stat, rel_tol=1e-12)
    assert math.isclose(res.p_value, p, rel_tol=1e-9)


def test_hand_checked_two_ones():
    # N=2, both lead with 1. E(1)=2*0.30103=0.60206; other bins sum to 2*0.69897.
    # chi2 = (2-0.60206)^2/0.60206 + 1.39794 = 3.245915 + 1.39794 = 4.643855
    # MAD  = (|1-0.30103| + 0.69897) / 9 = 0.155327
    res = benford_test([Decimal("1.00"), Decimal("150")], 1)
    assert res.n == 2
    assert math.isclose(res.chi2, 4.643855, abs_tol=1e-5)
    assert math.isclose(res.mad, 0.155327, abs_tol=1e-6)
    assert res.df == 8


def test_hand_checked_z():
    # po=.40, pe=.30103, N=100: |diff|=.09897, minus 1/(2N)=.005 -> .09397; se=sqrt(.30103*.69897/100)=.045871
    assert math.isclose(z_stat(0.40, 0.30103, 100), 2.0486, abs_tol=1e-3)
    # correction is skipped when larger than the gap
    assert math.isclose(z_stat(0.301, 0.30103, 10), 0.00003 / math.sqrt(0.30103 * 0.69897 / 10), rel_tol=1e-3)


def test_mad_bands_edges():
    assert mad_conformity(0.006, 1) == "close conformity"
    assert mad_conformity(0.0061, 1) == "acceptable conformity"
    assert mad_conformity(0.0149, 1) == "marginally acceptable"
    assert mad_conformity(0.0151, 1) == "nonconformity"
    assert mad_conformity(0.0012, 2) == "close conformity"
    assert mad_conformity(0.0023, 2) == "nonconformity"
    assert [b for b, _ in MAD_BANDS[2]] == [0.0012, 0.0018, 0.0022]


def test_benford_population_conforms_and_spike_found():
    import random

    rng = random.Random(7)
    amounts = [Decimal(str(round(10 ** rng.uniform(1, 6), 2))) for _ in range(20000)]
    res = benford_test(amounts, 1)
    assert res.conformity == "close conformity"
    planted = amounts + [Decimal("7650.00")] * 300
    res2 = benford_test(planted, 2, spike_z=3.0)
    assert 76 in res2.spikes
    assert res2.p_value < 1e-6
