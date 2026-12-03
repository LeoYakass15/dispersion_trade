"""Monthly dispersion trade with 1-month variance swaps.

Long dispersion = sell a variance swap on the index, buy variance swaps on the 10 stocks.
The trade earns when the stocks move a lot but not together, i.e. when realised
correlation ends up below the implied correlation paid at entry.
"""
import numpy as np
import pandas as pd

INDEX_VEGA = 100_000        # EUR per vol point on the index leg
INDEX_HALF_SPREAD = 0.25    # vol points paid when trading the index variance swap
STOCK_HALF_SPREAD = 0.50    # single-stock variance swaps are less liquid
STOCK_CAP = 2.5             # single-stock variance swaps are capped at 2.5 x strike


def var_swap_pnl(vega_notional, strike, realised, cap=None):
    """P&L of a LONG variance swap, vols in %.

    Variance notional = vega notional / (2 x strike), so that for small moves
    the swap gains about `vega_notional` per vol point of realised above strike.
    """
    if cap is not None:
        realised = np.minimum(realised, cap * strike)
    return vega_notional / (2 * strike) * (realised ** 2 - strike ** 2)


def stock_vegas(weights, index_strike, stock_strikes, weighting="vega"):
    """Vega notional of each stock leg.

    "vega":  stock vegas add up to the index vega (the trade is flat to a 1-point vol move).
    "theta": the stock legs cost as much time value as the index leg pays. A variance swap's
             theta is proportional to vega x strike, so the stock vegas are scaled down by
             index strike / average stock strike (about 0.7). Traders also call this
             "correlation-weighted", because that ratio is close to the square root of implied correlation.
    """
    w = weights / weights.sum()
    if weighting == "vega":
        ratio = 1.0
    elif weighting == "theta":
        ratio = index_strike / (w * stock_strikes).sum()
    else:
        raise ValueError(weighting)
    return w * INDEX_VEGA * ratio


def dispersion_backtest(prices, index, stock_iv, index_iv, weights, window=21, names=None, weighting="vega"):
    """Open a new trade every `window` business days, hold it to expiry. One row per trade.

    names: the stocks we buy variance on (default: all 10). The index leg never changes.
    """
    if names is not None:
        prices, stock_iv, weights = prices[names], stock_iv[names], weights[names]
    stock_ret = np.log(prices).diff()
    index_ret = np.log(index).diff()
    rows = []
    for start in range(1, len(prices) - window, window):
        d = prices.index[start]
        period = slice(start + 1, start + window + 1)            # the next 21 days
        rv_i = 100 * np.sqrt((index_ret.iloc[period] ** 2).sum() * 252 / window)
        rv_s = 100 * np.sqrt((stock_ret.iloc[period] ** 2).sum() * 252 / window)

        # Index leg: we SELL, so we receive the bid (strike minus half spread)
        k_i = index_iv.iloc[start] - INDEX_HALF_SPREAD
        index_leg = -var_swap_pnl(INDEX_VEGA, k_i, rv_i)

        # Stock legs: we BUY, so we pay the offer
        vegas = stock_vegas(weights, index_iv.iloc[start], stock_iv.iloc[start], weighting)
        k_s = stock_iv.iloc[start] + STOCK_HALF_SPREAD
        stock_legs = var_swap_pnl(vegas, k_s, rv_s, cap=STOCK_CAP)

        # Cost of the spreads, for information (P&L difference with mid strikes)
        cost = INDEX_VEGA * INDEX_HALF_SPREAD + vegas.sum() * STOCK_HALF_SPREAD

        rows.append({
            "date": d,
            "index_strike": index_iv.iloc[start],
            "index_realised": rv_i,
            "index_leg": index_leg,
            "stock_vega": vegas.sum(),
            "stock_legs": stock_legs.sum(),
            "dispersion_pnl": index_leg + stock_legs.sum(),
            "approx_cost": cost,
        })
    return pd.DataFrame(rows).set_index("date")


def perf_stats(pnl, periods_per_year=12):
    """Simple statistics for a series of monthly P&L in EUR."""
    cum = pnl.cumsum()
    return pd.Series({
        "Average P&L per year (kEUR)": pnl.mean() * periods_per_year / 1000,
        "Volatility per year (kEUR)": pnl.std() * np.sqrt(periods_per_year) / 1000,
        "Sharpe ratio": pnl.mean() / pnl.std() * np.sqrt(periods_per_year),
        "Winning months (%)": 100 * (pnl > 0).mean(),
        "Best month (kEUR)": pnl.max() / 1000,
        "Worst month (kEUR)": pnl.min() / 1000,
        "Max drawdown (kEUR)": (cum - cum.cummax()).min() / 1000,
    })
