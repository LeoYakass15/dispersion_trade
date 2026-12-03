"""Fictitious but realistic market: 10 large US stocks, the index they form, and 1-month implied vols.

The data is simulated with a one-factor model:
    stock return = beta x market factor + idiosyncratic noise
The market factor's volatility moves over time and jumps during stress episodes
(stylised versions of Feb 2018, Q4 2018, Covid 2020, 2022 and April 2025).
When market vol jumps, the common factor dominates and correlation rises, as in real markets.
"""
import numpy as np
import pandas as pd

# name: (index weight, beta to the market, idiosyncratic vol)
STOCKS = {
    "AAPL": (0.17, 1.00, 0.18),
    "MSFT": (0.16, 0.95, 0.16),
    "NVDA": (0.15, 1.50, 0.35),
    "AMZN": (0.11, 1.15, 0.22),
    "GOOGL": (0.10, 1.05, 0.20),
    "META": (0.08, 1.25, 0.28),
    "AVGO": (0.06, 1.30, 0.28),
    "TSLA": (0.06, 1.70, 0.45),
    "JPM": (0.06, 0.95, 0.17),
    "LLY": (0.05, 0.60, 0.22),
}
WEIGHTS = pd.Series({k: v[0] for k, v in STOCKS.items()})
BETAS = pd.Series({k: v[1] for k, v in STOCKS.items()})
IDIO_VOLS = pd.Series({k: v[2] for k, v in STOCKS.items()})

NORMAL_MARKET_VOL = 0.12          # long-run vol of the market factor
STRESS_MARKET_VOL = 0.20          # higher long-run level during the 2022 bear market

# date: (jump in log market vol, market factor return that day)
SHOCKS = {
    "2018-02-05": (0.9, -0.040),   # "Volmageddon"
    "2018-10-10": (0.5, -0.030),   # Q4 2018 sell-off
    "2018-12-24": (0.3, -0.025),
    "2020-02-24": (1.0, -0.035),   # Covid crash
    "2020-03-09": (0.5, -0.075),
    "2020-03-16": (0.3, -0.110),
    "2022-01-21": (0.4, -0.020),   # rate shock
    "2022-06-13": (0.3, -0.040),
    "2025-04-03": (1.0, -0.050),   # tariff shock
    "2025-04-04": (0.3, -0.055),
}

# Risk premia in implied vols (in vol points): index options are more expensive
# than single-stock options, because investors buy index puts for protection
# and exotic desks buy index vol to hedge their worst-of books.
STOCK_VOL_PREMIUM = 1.0
INDEX_VOL_PREMIUM = 3.0


def simulate_market(start="2016-01-01", end="2025-12-31", seed=7):
    """Return a daily DataFrame with stock prices, index level and 1M implied vols (in %)."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    n, dt = len(dates), 1 / 252
    names = list(STOCKS)

    # 1. Market vol: mean-reverting log-vol plus jumps on shock days
    log_vol = np.empty(n)
    log_vol[0] = np.log(NORMAL_MARKET_VOL)
    shock_jump = pd.Series(0.0, index=dates)
    shock_ret = pd.Series(np.nan, index=dates)
    for d, (jump, ret) in SHOCKS.items():
        shock_jump[pd.Timestamp(d)] = jump
        shock_ret[pd.Timestamp(d)] = ret
    for t in range(1, n):
        level = STRESS_MARKET_VOL if dates[t].year == 2022 else NORMAL_MARKET_VOL
        log_vol[t] = (log_vol[t - 1] + 6.0 * (np.log(level) - log_vol[t - 1]) * dt
                      + 0.9 * np.sqrt(dt) * rng.standard_normal() + shock_jump.iloc[t])
    market_vol = np.exp(log_vol)

    # 2. Daily returns: market factor plus idiosyncratic noise (a bit bigger in stress)
    factor = 0.12 * dt + market_vol * np.sqrt(dt) * rng.standard_normal(n)
    factor = np.where(shock_ret.notna(), shock_ret.fillna(0.0), factor)
    idio_scale = (market_vol / NORMAL_MARKET_VOL) ** 0.3
    idio = (IDIO_VOLS.values[None, :] * idio_scale[:, None] * np.sqrt(dt)
            * rng.standard_normal((n, len(names))))
    returns = factor[:, None] * BETAS.values[None, :] + idio
    returns[0] = 0.0

    # 3. 1-month implied vols = today's true vol + a risk premium + quote noise
    true_stock_var = (BETAS.values ** 2)[None, :] * market_vol[:, None] ** 2 \
        + (IDIO_VOLS.values[None, :] * idio_scale[:, None]) ** 2
    true_index_var = (WEIGHTS @ BETAS) ** 2 * market_vol ** 2 \
        + ((WEIGHTS.values ** 2)[None, :] * (IDIO_VOLS.values[None, :] * idio_scale[:, None]) ** 2).sum(axis=1)
    stock_iv = 100 * np.sqrt(true_stock_var) + STOCK_VOL_PREMIUM + 0.5 * rng.standard_normal((n, len(names)))
    index_iv = 100 * np.sqrt(true_index_var) + INDEX_VOL_PREMIUM + 0.5 * rng.standard_normal(n)

    prices = 100 * np.exp(np.cumsum(returns, axis=0))
    index_level = 1000 * np.exp(np.cumsum(returns @ WEIGHTS.values))   # fixed weights

    df = pd.DataFrame(prices, index=dates, columns=names).round(4)
    df["INDEX"] = index_level.round(4)
    for i, name in enumerate(names):
        df[f"IV_{name}"] = stock_iv[:, i].round(2)
    df["IV_INDEX"] = index_iv.round(2)
    df.index.name = "date"
    return df


def split_market(df):
    """Split the market file into prices, stock implied vols and index implied vol."""
    names = list(STOCKS)
    prices = df[names]
    stock_iv = df[[f"IV_{n}" for n in names]].set_axis(names, axis=1)
    return prices, df["INDEX"], stock_iv, df["IV_INDEX"]
