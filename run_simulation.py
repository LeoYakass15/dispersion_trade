"""Appendix: the same trade on a simulated market (daily data, 1-month swaps). Run: python run_simulation.py

Writes the simulated market to data/ and the charts and tables (prefix sim_) to results/.
"""
import os

import pandas as pd

from dispersion import plots
from dispersion.backtest import dispersion_backtest, perf_stats
from dispersion.correlation import correlation_table
from dispersion.market import WEIGHTS, simulate_market, split_market

OUT = "results"
pd.set_option("display.width", 160)
pd.set_option("display.precision", 2)
pd.set_option("display.max_columns", 10)
os.makedirs(OUT, exist_ok=True)
os.makedirs("data", exist_ok=True)

# 1. Fictitious market (same numbers every run thanks to the seed)
market = simulate_market(seed=7)
market.to_csv("data/simulated_market.csv")
prices, index, stock_iv, index_iv = split_market(market)
print(f"Market: {len(market)} days, {market.index[0]:%Y-%m-%d} to {market.index[-1]:%Y-%m-%d}")

# 2. Implied vs realised correlation
table = correlation_table(prices, index, stock_iv, index_iv, WEIGHTS)
summary = pd.DataFrame({
    "average": table.mean(),
    "min": table.min(),
    "max": table.max(),
}).T[["index_iv", "avg_stock_iv", "implied_corr", "realised_corr_next", "corr_premium"]]
print("\n== Vols (%) and correlations ==")
print(summary)
summary.to_csv(f"{OUT}/sim_correlation_summary.csv")
print(f"Implied correlation above realised: {100 * (table['corr_premium'] > 0).mean():.0f}% of days")

# 3. Monthly dispersion trade
bt = dispersion_backtest(prices, index, stock_iv, index_iv, WEIGHTS)
bt = bt.join(table[["implied_corr", "realised_corr_next"]])
bt.to_csv(f"{OUT}/sim_trades.csv")

perf = pd.DataFrame({
    "Dispersion": perf_stats(bt["dispersion_pnl"]),
    "Short index variance": perf_stats(bt["index_leg"]),
    "Dispersion before spreads": perf_stats(bt["dispersion_pnl"] + bt["approx_cost"]),
})
print("\n== Performance, EUR 100k vega on the index ==")
print(perf)
perf.to_csv(f"{OUT}/sim_performance.csv")

yearly = (bt[["dispersion_pnl", "index_leg"]].groupby(bt.index.year).sum() / 1000).round(0)
yearly.columns = ["Dispersion (kEUR)", "Short index variance (kEUR)"]
print("\n== P&L per year ==")
print(yearly)
yearly.to_csv(f"{OUT}/sim_yearly_pnl.csv")

worst = bt.nsmallest(5, "dispersion_pnl")[["implied_corr", "realised_corr_next", "dispersion_pnl", "index_leg"]]
worst[["dispersion_pnl", "index_leg"]] = (worst[["dispersion_pnl", "index_leg"]] / 1000).round(0)
worst.columns = ["Implied corr", "Realised corr", "Dispersion (kEUR)", "Short index var (kEUR)"]
print("\n== 5 worst months (trade start date) for the dispersion trade ==")
print(worst)
worst.to_csv(f"{OUT}/sim_worst_months.csv")

link = bt["dispersion_pnl"].corr(bt["realised_corr_next"] - bt["implied_corr"])
print(f"\nCorrelation between dispersion P&L and (realised - implied correlation): {link:.2f}")

# 4. Charts
plots.plot_vols(table, f"{OUT}/sim_01_index_vs_stock_vols.png")
plots.plot_correlation(table, f"{OUT}/sim_02_implied_vs_realised_correlation.png")
plots.plot_cumulative(bt, f"{OUT}/sim_03_cumulative_pnl.png")
plots.plot_pnl_vs_correlation(bt, f"{OUT}/sim_04_pnl_vs_correlation.png")
plots.plot_vol_exposure(bt, f"{OUT}/sim_05_vol_exposure.png")
print(f"\nCharts and tables saved in {OUT}/")
