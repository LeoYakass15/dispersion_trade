"""Dispersion trading on real data, 2009-2026. Run: python run_analysis.py

Needs:
- data/bloomberg/  Bloomberg 3-month ATM vols (month-end), vol surfaces of 29 Oct 2026, Cboe COR3M
                   (not published: licence)
- data/yahoo/dispersion_prices.csv  Yahoo Finance daily closes of the 10 stocks and the S&P 500
- data/fred/VXVCLS.csv              Cboe 3-month S&P 500 volatility index (VXV), from FRED
"""
import os

import numpy as np
import pandas as pd

from dispersion import plots
from dispersion.real_backtest import (book_stats, corr_one_date, load_vol3m, load_vxv,
                                      monthly_implied_corr, real_backtest)
from dispersion.real_market import SHARES, atm_vol, cap_weights

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 10)
OUT = "results"
DAY = "2026-10-29"
NAMES = list(SHARES)
os.makedirs(OUT, exist_ok=True)

vols, month_prices = load_vol3m()
vxv = load_vxv("data/fred/VXVCLS.csv", vols.index)
closes = pd.read_csv("data/yahoo/dispersion_prices.csv", index_col=0, parse_dates=True)
cor3m = pd.read_csv("data/bloomberg/cor3m_monthly.csv", index_col=0, parse_dates=True)["COR3M"] / 100

# 1. Real dispersion backtest: every month, a new 3-month trade (three trades always running)
bt = real_backtest(vols, month_prices, closes, vxv)
print(f"== Real backtest: {len(bt)} trades, {bt.index[0]:%Y-%m} to {bt['end'].iloc[-1]:%Y-%m} ==")
print(f"Implied correlation {bt['implied_corr'].mean():.2f} vs realised {bt['realised_corr'].mean():.2f}; "
      f"implied above realised in {100 * (bt['implied_corr'] > bt['realised_corr']).mean():.0f}% of trades")
print(f"S&P 500 variance strike (VXV) above ATM vol by {(bt['spx_strike'] - bt['spx_atm_vol']).mean():.1f} vol points on average")

bt_atm = real_backtest(vols, month_prices, closes, vols["SPX"], stock_addon=0)   # strikes = ATM vols
perf = pd.DataFrame({
    "Dispersion": book_stats(bt["dispersion_pnl"]),
    "Short S&P 500 variance": book_stats(bt["index_leg"]),
    "Dispersion, ATM strikes": book_stats(bt_atm["dispersion_pnl"]),
}).round(2)
print(perf)
perf.to_csv(f"{OUT}/performance.csv")

yearly = (bt[["dispersion_pnl", "index_leg"]].groupby(bt.index.year).sum() / 1000).round(0)
yearly.columns = ["Dispersion (kUSD)", "Short S&P 500 variance (kUSD)"]
yearly.index.name = "entry year"
yearly.to_csv(f"{OUT}/yearly_pnl.csv")

worst = bt.nsmallest(4, "dispersion_pnl")[["implied_corr", "realised_corr", "spx_strike", "spx_realised",
                                           "dispersion_pnl", "index_leg"]].round(2)
print(f"\nWorst trades (entry date):\n{worst}")
numbers = ["n_stocks", "implied_corr", "realised_corr", "spx_strike", "spx_realised",
           "avg_stock_strike", "avg_stock_realised", "index_leg", "stock_legs", "dispersion_pnl"]
bt[["end"]].join(bt[numbers].round(3)).to_csv(f"{OUT}/trades.csv")
print(f"Correlation of P&L with (realised - implied correlation): "
      f"{bt['dispersion_pnl'].corr(bt['realised_corr'] - bt['implied_corr']):.2f}")
print(f"Correlation of P&L with the S&P 500 vol surprise: dispersion "
      f"{bt['dispersion_pnl'].corr(bt['spx_realised'] - bt['spx_strike']):.2f}, short index variance "
      f"{bt['index_leg'].corr(bt['spx_realised'] - bt['spx_strike']):.2f}")

# 2. Trade design: vega or theta weighting, 10 / 5 / 3 stocks
versions = {"10 stocks": None, "5 stocks": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"],
            "3 stocks": ["AAPL", "MSFT", "NVDA"]}
design = {}
for label, names in versions.items():
    for weighting in ["vega", "theta"]:
        b = real_backtest(vols, month_prices, closes, vxv, names=names, weighting=weighting)
        design[f"{label}, {weighting}"] = book_stats(b["dispersion_pnl"])
design = pd.DataFrame(design).round(2)
print(f"\n== Trade design ==\n{design}")
design.to_csv(f"{OUT}/trade_design.csv")

# 3. Today: 29 Oct 2026 snapshot from the Bloomberg vol surfaces
surface = pd.read_csv("data/bloomberg/atm_vols_2026-10-29.csv", parse_dates=["expiry"])
stock_vols = pd.Series({n: atm_vol(surface, n, DAY) for n in NAMES})
index_vol = atm_vol(surface, "SPX", DAY)
w = cap_weights(closes.loc[DAY])
implied_today = corr_one_date(index_vol, stock_vols, w)
last_3m = np.log(closes).diff().loc[:DAY].iloc[-63:]
rv = 100 * last_3m.std() * np.sqrt(252)
realised_last_3m = corr_one_date(rv["^GSPC"], rv[NAMES], w)
history = monthly_implied_corr(vols, month_prices)
snapshot = pd.Series({
    "S&P 500 3M ATM vol": index_vol,
    "Weighted average stock 3M ATM vol": (w * stock_vols).sum(),
    "Implied correlation, 29 Oct 2026": implied_today,
    "Realised correlation, last 3 months": realised_last_3m,
    "Implied correlation, 2009-2026 average": history.mean(),
    "Months with a lower implied correlation (%)": 100 * (history < implied_today).mean(),
}).round(3)
print(f"\n== 29 Oct 2026 ==\n{snapshot}")
snapshot.to_csv(f"{OUT}/snapshot_2026-10-29.csv", header=["value"])

# 4. Charts
plots.plot_real_correlation(bt, cor3m, f"{OUT}/01_implied_vs_realised_correlation.png")
plots.plot_real_backtest(bt, f"{OUT}/02_cumulative_pnl.png")
plots.plot_strike_choice(pd.Series({
    "ATM strikes\n(no skew)": perf.loc["Average P&L per year (kUSD)", "Dispersion, ATM strikes"],
    "Real strikes\n(VXV for the index)": perf.loc["Average P&L per year (kUSD)", "Dispersion"],
}), f"{OUT}/03_strike_choice.png")
plots.plot_trade_design(design, f"{OUT}/04_trade_design.png")
plots.plot_snapshot(stock_vols, index_vol, (w * stock_vols).sum(), implied_today, f"{OUT}/05_snapshot_2026-10-29.png")
print(f"\nCharts and tables saved in {OUT}/")
