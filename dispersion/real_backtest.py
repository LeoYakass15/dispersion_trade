"""Dispersion backtest on real data, 2009-2026.

Each month-end I open a 3-month trade and hold it to expiry, so three trades are
always running. Each trade has USD 33k of vega on the index, so the book carries
about USD 100k of vega in total, like the fictitious backtest.

- Index leg: SELL a 3-month variance swap on the S&P 500. Strike = Cboe VXV
  (3-month S&P 500 volatility index, computed like a variance swap strike).
- Stock legs: BUY 3-month variance swaps on the 10 stocks, vega-neutral,
  market-cap weights. Strike = Bloomberg 3-month ATM vol + a small skew add-on.
- Payoff: realised vol from Yahoo daily closes over the 3 months.
"""
import glob
import os

import numpy as np
import pandas as pd

from dispersion.backtest import INDEX_HALF_SPREAD, STOCK_CAP, STOCK_HALF_SPREAD, var_swap_pnl
from dispersion.real_market import SHARES

TRADE_VEGA = 100_000 / 3   # USD per vol point on the index leg of each monthly trade
STOCK_SKEW_ADDON = 0.5     # vol points: single-stock smiles are almost flat
MIN_STOCKS = 7             # trade only when at least 7 of the 10 stocks have data


def corr_one_date(index_vol, stock_vols, weights):
    """Cboe formula for one date: index vol (number), stock vols and weights (Series)."""
    ws = weights * stock_vols
    diagonal = (ws ** 2).sum()
    return (index_vol ** 2 - diagonal) / (ws.sum() ** 2 - diagonal)


def load_vol3m(folder="data/bloomberg/vol3m_monthly"):
    """Month-end 3-month ATM implied vols (in %) and prices, one column per name."""
    vols, prices = {}, {}
    for path in sorted(glob.glob(os.path.join(folder, "*_vol3m_monthly.csv"))):
        name = os.path.basename(path).split("_")[0].upper()
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        vols[name], prices[name] = df["vol_3m_atm"], df["last_price"]
    return pd.DataFrame(vols), pd.DataFrame(prices)


def load_vxv(path, dates):
    """Cboe VXV (FRED series VXVCLS) on the month-end dates of the Bloomberg data."""
    vxv = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0].dropna()
    return vxv.reindex(dates, method="ffill")


def market_cap_weights(prices, date, names):
    caps = pd.Series({n: prices.loc[date, n] * SHARES[n] for n in names})
    return caps / caps.sum()


def monthly_implied_corr(vols, prices):
    """Implied correlation of the 10 stocks each month-end (Cboe formula on ATM vols)."""
    out = {}
    for d in vols.index:
        v = vols.loc[d].drop("SPX").dropna()
        if pd.isna(vols.loc[d, "SPX"]) or len(v) < MIN_STOCKS:
            continue
        out[d] = corr_one_date(vols.loc[d, "SPX"], v, market_cap_weights(prices, d, v.index))
    return pd.Series(out)


def real_backtest(vols, prices, daily_closes, index_strikes, stock_addon=STOCK_SKEW_ADDON,
                  index_cap=None, months=3, names=None, weighting="vega"):
    """One new trade every month-end, held `months` months. One row per trade (P&L in USD).

    names: stocks we buy variance on (default: all 10). weighting: "vega" or "theta",
    as in dispersion.backtest.stock_vegas.
    """
    returns = np.log(daily_closes).diff()
    dates = vols.index
    rows = []
    for k in range(len(dates) - months):
        start, end = dates[k], dates[k + months]
        v = vols.loc[start].drop("SPX").dropna()
        if pd.isna(vols.loc[start, "SPX"]) or len(v) < MIN_STOCKS:
            continue
        w_all = market_cap_weights(prices, start, v.index)
        if names is not None:
            v = v[[n for n in names if n in v.index]]
        w = w_all[v.index] / w_all[v.index].sum()
        traded = list(v.index)

        period = returns.loc[(returns.index > start) & (returns.index <= end)]
        rv = 100 * np.sqrt((period[traded + ["^GSPC"]] ** 2).sum() * 252 / len(period))

        # Sell index variance at the bid
        k_index = index_strikes[start] - INDEX_HALF_SPREAD
        index_leg = -var_swap_pnl(TRADE_VEGA, k_index, rv["^GSPC"], cap=index_cap)
        # Buy stock variance at the offer (vega-neutral: stock vegas add up to the index vega)
        k_stocks = v + stock_addon + STOCK_HALF_SPREAD
        ratio = 1.0 if weighting == "vega" else index_strikes[start] / (w * (v + stock_addon)).sum()
        stock_legs = var_swap_pnl(w * TRADE_VEGA * ratio, k_stocks, rv[traded], cap=STOCK_CAP).sum()

        rows.append({
            "start": start, "end": end, "n_stocks": len(traded),
            "spx_atm_vol": vols.loc[start, "SPX"], "spx_strike": index_strikes[start],
            "spx_realised": rv["^GSPC"],
            "avg_stock_strike": (w * (v + stock_addon)).sum(), "avg_stock_realised": (w * rv[traded]).sum(),
            "implied_corr": corr_one_date(vols.loc[start, "SPX"], v, w),
            "realised_corr": corr_one_date(rv["^GSPC"], rv[traded], w),
            "index_leg": index_leg, "stock_legs": stock_legs, "dispersion_pnl": index_leg + stock_legs,
        })
    return pd.DataFrame(rows).set_index("start")


def book_stats(pnl):
    """Statistics of the book (three overlapping trades of USD 33k vega = USD 100k vega)."""
    years = len(pnl) / 12
    yearly = pnl.groupby(pnl.index.year).sum()
    cum = pnl.cumsum()
    return pd.Series({
        "Average P&L per year (kUSD)": pnl.sum() / years / 1000,
        "Winning trades (%)": 100 * (pnl > 0).mean(),
        "Winning years (%)": 100 * (yearly > 0).mean(),
        "Worst trade (kUSD)": pnl.min() / 1000,
        "Worst year (kUSD)": yearly.min() / 1000,
        "Max drawdown (kUSD)": (cum - cum.cummax()).min() / 1000,
        "Sharpe ratio (yearly P&L)": yearly.mean() / yearly.std(),
    })
