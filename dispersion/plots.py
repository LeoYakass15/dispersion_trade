"""Charts for the dispersion study."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BLUE, ORANGE, GREY, RED = "#1f5fa8", "#e07b20", "#8c8c8c", "#c0392b"
plt.rcParams.update({"figure.dpi": 120, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})


def plot_vols(table, path):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(table.index, table["avg_stock_iv"], color=ORANGE, lw=1, label="Average single-stock implied vol (like VIXEQ)")
    ax.plot(table.index, table["index_iv"], color=BLUE, lw=1, label="Index implied vol (like VIX)")
    ax.set_ylabel("1-month implied vol (%)")
    ax.set_title("The index is always less volatile than its stocks: the gap is diversification")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_correlation(table, path):
    monthly = table[["implied_corr", "realised_corr_next"]].resample("ME").mean().dropna()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"width_ratios": [2.2, 1]})
    ax1.plot(monthly.index, monthly["implied_corr"], color=BLUE, label="Implied correlation (paid at entry)")
    ax1.plot(monthly.index, monthly["realised_corr_next"], color=ORANGE, label="Correlation realised over the next month")
    ax1.fill_between(monthly.index, monthly["implied_corr"], monthly["realised_corr_next"],
                     where=monthly["implied_corr"] > monthly["realised_corr_next"], color=BLUE, alpha=0.12)
    ax1.fill_between(monthly.index, monthly["implied_corr"], monthly["realised_corr_next"],
                     where=monthly["implied_corr"] <= monthly["realised_corr_next"], color=RED, alpha=0.25)
    ax1.set_title("Implied correlation is usually above realised (blue), except in crashes (red)")
    ax1.legend(loc="upper left", fontsize=8)
    premium = 100 * table["corr_premium"].dropna()
    ax2.hist(premium, bins=50, color=BLUE, alpha=0.8)
    ax2.axvline(premium.mean(), color="black", ls="--", lw=1)
    ax2.axvline(0, color=RED, lw=1)
    ax2.set_title(f"Correlation premium, average {premium.mean():.0f} points")
    ax2.set_xlabel("Implied minus realised correlation (points)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_cumulative(bt, path):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(bt.index, bt["dispersion_pnl"].cumsum() / 1e6, color=BLUE, lw=2, label="Dispersion (short index var, long stock vars)")
    ax.plot(bt.index, bt["index_leg"].cumsum() / 1e6, color=GREY, lw=1.2, label="Short index variance only")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylabel("Cumulative P&L (EUR m)")
    ax.set_title("Dispersion earns less than selling index vol, but loses far less in crashes")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_pnl_vs_correlation(bt, path):
    x = 100 * (bt["realised_corr_next"] - bt["implied_corr"])
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(x, bt["dispersion_pnl"] / 1000, color=BLUE, s=18, alpha=0.7)
    ax.axhline(0, color="black", lw=0.8)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Realised minus implied correlation (points)")
    ax.set_ylabel("Monthly dispersion P&L (kEUR)")
    ax.set_title("The dispersion trade is a bet on correlation")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_vol_exposure(bt, path):
    x = bt["index_realised"] - bt["index_strike"]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(x, bt["index_leg"] / 1000, color=GREY, s=16, alpha=0.6, label="Short index variance")
    ax.scatter(x, bt["dispersion_pnl"] / 1000, color=BLUE, s=16, alpha=0.8, label="Dispersion")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xlabel("Index realised vol minus implied vol (points)")
    ax.set_ylabel("Monthly P&L (kEUR)")
    ax.set_title("Selling index vol is a bet on vol, dispersion much less")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_snapshot(stock_vols, index_vol, avg_stock_vol, implied_corr, path):
    """29 Oct 2026: 3-month ATM vol of each stock vs the S&P 500."""
    v = stock_vols.sort_values()
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.barh(v.index, v.values, color=ORANGE, alpha=0.85)
    ax.axvline(avg_stock_vol, color=ORANGE, ls="--", lw=1.2, label=f"Weighted average stock vol: {avg_stock_vol:.1f}%")
    ax.axvline(index_vol, color=BLUE, lw=2, label=f"S&P 500 vol: {index_vol:.1f}%")
    for i, x in enumerate(v.values):
        ax.text(x + 0.4, i, f"{x:.1f}", va="center", fontsize=8)
    ax.set_xlabel("3-month at-the-money implied vol (%)")
    ax.set_title(f"29 Oct 2026: stocks are twice as volatile as the index -> implied correlation {implied_corr:.2f}")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_real_backtest(bt, path):
    """Cumulative P&L of the real backtest, by trade expiry date."""
    by_end = bt.groupby("end")[["dispersion_pnl", "index_leg"]].sum().cumsum() / 1e6
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(by_end.index, by_end["dispersion_pnl"], color=BLUE, lw=2, label="Dispersion (short S&P 500 var, long 10 stocks var)")
    ax.plot(by_end.index, by_end["index_leg"], color=GREY, lw=1.2, label="Short S&P 500 variance only")
    ax.axhline(0, color="black", lw=0.8)
    ax.annotate("Covid", (pd.Timestamp("2020-04-30"), by_end.loc["2020-04-30", "index_leg"]),
                xytext=(25, -25), textcoords="offset points", fontsize=8,
                arrowprops={"arrowstyle": "-", "color": GREY, "lw": 0.6})
    ax.set_ylabel("Cumulative P&L (USD m)")
    ax.set_title("Real data 2009-2026: same story as the simulation, smaller crash loss")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_strike_choice(versions, path):
    """Average P&L per year of the real dispersion book for different strike assumptions."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    colors = [RED if x < 0 else BLUE for x in versions.values]
    ax.bar(versions.index, versions.values, color=colors)
    for i, x in enumerate(versions.values):
        ax.text(i, x + (30 if x >= 0 else -30), f"{x:.0f}", ha="center", va="bottom" if x >= 0 else "top", fontsize=9)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylim(min(versions.min() * 1.6, 0), versions.max() * 1.12)
    ax.set_ylabel("Average P&L per year (kUSD)")
    ax.set_title("The trade only pays because index variance trades above ATM vol (skew)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_real_correlation(bt, cor3m, path):
    """Implied correlation of my 10 stocks at entry vs the correlation realised over the next 3 months."""
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.plot(bt.index, bt["implied_corr"], color=BLUE, lw=1.6, label="Implied correlation of my 10 stocks (Bloomberg 3M ATM vols)")
    ax.plot(bt.index, bt["realised_corr"], color=ORANGE, lw=1.2, label="Correlation realised over the next 3 months")
    ax.plot(cor3m.loc[bt.index[0]:].index, cor3m.loc[bt.index[0]:], color=GREY, lw=0.9, ls="--",
            label="Cboe COR3M (top 50 S&P 500 stocks), for reference")
    ax.fill_between(bt.index, bt["implied_corr"], bt["realised_corr"],
                    where=bt["realised_corr"] > bt["implied_corr"], color=RED, alpha=0.25)
    ax.axhline(0, color="black", lw=0.6)
    ax.set_ylabel("Correlation")
    ax.set_title("Implied correlation is above realised most of the time, except in crashes (red)")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_trade_design(design, path):
    """Average P&L per year and max drawdown for each version of the trade."""
    groups = ["10 stocks", "5 stocks", "3 stocks"]
    x = range(len(groups))
    rows = [("Average P&L per year (kUSD)", "Average P&L per year (kUSD)"), ("Max drawdown (kUSD)", "Max drawdown (kUSD)")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    for ax, (row, title) in zip(axes, rows):
        for k, (weighting, color) in enumerate([("vega", BLUE), ("theta", ORANGE)]):
            vals = design.loc[row, [f"{g}, {weighting}" for g in groups]]
            pos = [i + (k - 0.5) * 0.36 for i in x]
            ax.bar(pos, vals, width=0.36, color=color, label=f"{weighting}-neutral")
            for p_, v in zip(pos, vals):
                ax.text(p_, v, f"{v:.0f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
        ax.set_xticks(list(x))
        ax.set_xticklabels(groups)
        ax.set_title(title)
        ax.axhline(0, color="black", lw=0.8)
    lo = design.loc["Max drawdown (kUSD)"].min()
    axes[1].set_ylim(lo * 1.15, 0)
    axes[0].set_ylim(0, design.loc["Average P&L per year (kUSD)"].max() * 1.15)
    axes[0].legend(loc="lower right", fontsize=8)
    fig.suptitle("Same return whatever the design, but theta weighting loses much more in Covid")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
