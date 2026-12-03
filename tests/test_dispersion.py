"""Unit tests (pytest). Run with: python -m pytest -q"""
import numpy as np
import pandas as pd

from dispersion.backtest import var_swap_pnl
from dispersion.correlation import average_correlation
from dispersion.market import WEIGHTS, simulate_market

W = pd.Series({"A": 0.5, "B": 0.5})


def index_vol(s1, s2, rho):
    return np.sqrt(0.25 * s1 ** 2 + 0.25 * s2 ** 2 + 2 * 0.25 * rho * s1 * s2)


def test_formula_gives_back_the_correlation():
    vols = pd.DataFrame({"A": [20.0], "B": [40.0]})
    rho = average_correlation(pd.Series([index_vol(20, 40, 0.3)]), vols, W)
    assert np.isclose(rho.iloc[0], 0.3)


def test_index_vol_equal_to_average_vol_means_correlation_one():
    vols = pd.DataFrame({"A": [20.0], "B": [40.0]})
    rho = average_correlation(pd.Series([30.0]), vols, W)
    assert np.isclose(rho.iloc[0], 1.0)


def test_var_swap_pays_zero_at_strike_and_vega_for_small_moves():
    assert var_swap_pnl(100_000, 20, 20) == 0
    # 1 vol point above strike: about the vega notional (a bit more, convexity)
    pnl = var_swap_pnl(100_000, 20, 21)
    assert 100_000 < pnl < 103_000


def test_var_swap_is_convex():
    up = var_swap_pnl(100_000, 20, 30)
    down = var_swap_pnl(100_000, 20, 10)
    assert up > -down          # gains more on +10 points than it loses on -10


def test_cap_limits_the_payout():
    assert var_swap_pnl(1, 20, 100, cap=2.5) == var_swap_pnl(1, 20, 50)


def test_simulated_market_is_realistic():
    m = simulate_market(seed=1)
    assert np.isclose(WEIGHTS.sum(), 1.0)
    assert (m["IV_INDEX"] < m[[c for c in m if c.startswith("IV_") and c != "IV_INDEX"]].mean(axis=1)).mean() > 0.95
    assert 10 < m["IV_INDEX"].mean() < 30


def test_atm_vol_interpolates_total_variance():
    from dispersion.real_market import atm_vol
    surface = pd.DataFrame({"name": "X", "expiry": pd.to_datetime(["2027-01-01", "2027-07-02"]),
                            "atm_vol": [20.0, 20.0]})
    # flat term structure: any maturity in between gives the same vol
    assert np.isclose(atm_vol(surface, "X", "2026-10-01", days=180), 20.0)


def test_vega_weighting_matches_index_vega_and_theta_weighting_is_smaller():
    from dispersion.backtest import INDEX_VEGA, stock_vegas
    w = pd.Series({"A": 0.6, "B": 0.4})
    strikes = pd.Series({"A": 30.0, "B": 40.0})
    assert np.isclose(stock_vegas(w, 20.0, strikes, "vega").sum(), INDEX_VEGA)
    # theta-neutral: total stock vega = index vega x 20 / 34
    assert np.isclose(stock_vegas(w, 20.0, strikes, "theta").sum(), INDEX_VEGA * 20 / 34)
