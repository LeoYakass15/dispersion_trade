# Equity Dispersion Trading: Selling Implied Correlation

An index is less volatile than the stocks inside it, because the stocks do not all
move together. Option prices on the index and on its stocks therefore tell us what
**correlation** the market expects between the stocks: the **implied correlation**.

Implied correlation is usually too high. A **dispersion trade** sells it: sell
volatility on the index, buy volatility on the stocks. I backtested this trade as a
hedge fund would run it, on real data from 2009 to 2026: the S&P 500 against its
10 largest stocks (AAPL, MSFT, NVDA, AMZN, GOOGL, META, AVGO, TSLA, JPM, LLY).

**Main results (USD 100k of vega, 2009-2026)**
- Implied correlation was above realised correlation in 74% of trades (0.21 vs 0.15 on average).
- Dispersion earned **USD 1.07m a year**, positive in 17 of 18 years, Sharpe ratio 1.14.
- Selling S&P 500 variance alone earned a bit more (USD 1.26m), but lost USD 8.0m in
  Covid, against **USD 3.0m** for dispersion.
- Today (29 Oct 2026) implied correlation is 0.08, in the lowest 20% of its history:
  the trade pays very little right now.

![Cumulative P&L](results/02_cumulative_pnl.png)

## 1. Implied correlation

For an index with weights *wᵢ* and stock vols *σᵢ*:

σ²_index = Σ wᵢ² σᵢ² + Σ_{i≠j} wᵢ wⱼ ρ σᵢ σⱼ

If we put the same correlation ρ between every pair of stocks, we can solve for it.
This is the formula of the Cboe implied correlation index (COR3M):

ρ = (σ²_index − Σ wᵢ² σᵢ²) / Σ_{i≠j} wᵢ wⱼ σᵢ σⱼ

- With **implied vols** (option prices) we get the **implied correlation**.
- With the vols **realised** over the next 3 months we get the **realised correlation**.

I use Bloomberg's 3-month at-the-money vols of the S&P 500 and of the 10 stocks at
every month-end, and market-cap weights.

![Implied vs realised correlation](results/01_implied_vs_realised_correlation.png)

Implied correlation is above realised most of the time. The gap is the
**correlation risk premium**. It is paid by two kinds of investors:
- **Structured products desks.** Banks sell worst-of autocalls (like my Phoenix
  project). The desk loses money when correlation rises, so it buys correlation back:
  it buys index vol and sells single-stock vol.
- **Investors buying index puts** for crash protection.

Both push index vol up, so implied correlation is too high. The dispersion trader
takes the other side and gets paid for it. The risk: in a crash, every stock falls
at the same time and correlation jumps (red areas: 2011, Covid 2020, April 2025).

## 2. The trade

Every month-end I open a new 3-month trade and hold it to expiry, so three trades
are always running (USD 33k of vega each, USD 100k in total).

| Leg | Position | Strike |
|---|---|---|
| S&P 500 | **Sell** a 3-month variance swap | Cboe VIX3M, formerly VXV (computed like the VIX, but for 3 months) |
| 10 stocks | **Buy** 3-month variance swaps, vega = weight × index vega | Bloomberg ATM vol + 0.5 vol point |

- A variance swap pays vega notional / (2 × strike) × (realised vol² − strike²): about
  the vega notional per vol point of realised vol above the strike. No delta hedging.
- **Vega-neutral**: the stock vegas add up to the index vega, so a move of all vols
  by the same number of points does not change the P&L. What is left is correlation.
- Realised vols come from Yahoo daily closes over the 3 months of the trade.
- Costs: 0.25 vol point to sell the index, 0.50 to buy each stock. Single-stock
  variance swaps are capped at 2.5 × strike, as in the market.
- Benchmark: the index leg alone (**short S&P 500 variance**).

**Why VXV and not the ATM vol for the index?** A variance swap is priced from the
whole smile, not only the ATM option. The S&P 500 smile is very steep (on 29 Oct 2026
the 3-month vol is 21.9% at 90% of spot against 11.5% at 110%), so index variance
trades well above the ATM vol: VXV was 3.8 vol points above the ATM vol on average.
Single-stock smiles are almost flat, hence the small 0.5 point add-on.

## 3. Results

| USD 100k vega, 2009-2026 | Dispersion | Short S&P 500 variance |
|---|---|---|
| Average P&L per year | **USD 1.07m** | USD 1.26m |
| Winning trades | 83% | 86% |
| Winning years | **17 of 18** | 16 of 18 |
| Worst trade (USD 33k vega) | **−USD 1.4m** | −USD 3.2m |
| Max drawdown | **−USD 3.0m** | −USD 8.0m |
| Sharpe ratio (yearly P&L) | **1.14** | 0.89 |

**1. It works, and it is a bet on correlation.** The P&L of each trade goes down when
realised correlation ends above implied (correlation −0.58).

**2. It is much less a bet on vol than selling index vol.** The short S&P 500
variance P&L follows the vol surprise almost one for one (correlation −0.93). For
dispersion it is −0.53: when vol explodes, the long stock variance swaps pay back a
large part of the index loss. The stock legs cost only USD 185k a year: cheap insurance.

**3. Covid is the crash that matters.** The three trades opened in Dec 2019, Jan 2020
and Feb 2020 lost USD 3.0m together. The worst one went in at an implied correlation
of 0.18 and saw 0.78. Short index variance lost USD 8.0m over the same trades.

**4. The premium comes from the index skew.** If I strike the index leg at the ATM
vol instead of VXV, the trade loses money (−USD 158k a year). The dispersion trader
is mostly paid for selling the expensive downside of the index smile.

![Strike choice](results/03_strike_choice.png)

## 4. Trade design: weighting and number of names

Two choices define a dispersion trade, tested on the same real data:
- **Weighting.** Vega-neutral (my base case), or **theta-neutral**: the stock legs cost
  as much time value as the index leg earns. Stock vols are higher, so theta-neutral
  buys about 70% as much stock vega.
- **Names.** Buy variance on the 10 stocks, on the 5 largest, or on the 3 largest.
  The index leg stays the S&P 500.

![Trade design](results/04_trade_design.png)

| | 10 stocks, vega | 10 stocks, theta | 5 stocks, vega | 3 stocks, vega |
|---|---|---|---|---|
| Average P&L per year | USD 1.07m | USD 1.08m | USD 0.96m | USD 1.02m |
| Max drawdown | −USD 3.0m | −USD 4.5m | −USD 3.3m | −USD 2.4m |
| Sharpe ratio | 1.14 | 1.18 | 1.02 | 1.13 |

1. **Theta-neutral does not earn more, but loses 50% more in Covid.** With less stock
   vega the trade is closer to plain short vol. Vega-neutral is the cleaner bet.
2. **The number of names barely matters here**, because the largest stocks carry most
   of the weight (the top 3 are about half of the 10-stock basket today). In practice fewer, more liquid names
   would cut costs. With more names the trade is closer to a pure correlation bet.

## 5. How a fund would run it

**Where the edge comes from.** Not from a forecast: it is a risk premium paid by
hedgers (structured products desks, index put buyers). It should last because they
need the insurance, but it is paid for one risk: correlation jumping in a crash.

**Sizing.** Size on the crash, not on the volatility of the P&L. Covid cost USD 3.0m
on USD 100k of vega, about three years of average P&L. With a USD 3m loss limit on the
trade, USD 100k of vega is the maximum, and the next crash can be worse.

**What I would add.** A small long position in S&P 500 puts or VIX calls to cut the
crash quarter, paid with part of the premium.

**Should the fund trade it today?**

![Snapshot](results/05_snapshot_2026-10-29.png)

| 29 Oct 2026 (Bloomberg vol surfaces) | |
|---|---|
| S&P 500 3-month ATM vol | 14.7% |
| Weighted average vol of the 10 stocks | 32.8% |
| Implied correlation of the 10 stocks | **0.08** (2009-2026 average: 0.20) |
| Cboe COR3M (top 50 stocks, end of October) | 0.16 |

The stocks are more than twice as volatile as the index, so options price a very
low correlation: only 20% of past months were lower. Selling correlation at 0.08
leaves little room before a crash wipes out the gain. I would trade small, or wait
for implied correlation to come back towards its average.

## Appendix: the same trade on a simulated market

Before getting the Bloomberg history I built the trade on a simulated market (10
stocks, one-factor model with stress episodes, daily 1-month variance swaps). It gives
the same picture: Sharpe ratio 0.98 for dispersion against 0.78 for short index
variance, worst month 3.6 times smaller. Code in `dispersion/market.py` and
`dispersion/backtest.py`, run with `python run_simulation.py` (charts `sim_*`).

![Simulated market](results/sim_03_cumulative_pnl.png)

## Run it

```
pip install -r requirements.txt
python run_analysis.py      # real data, parts 1-5
python run_simulation.py    # appendix
python -m pytest -q         # 8 tests
```

Data: `data/yahoo/` (Yahoo Finance closes), `data/fred/VXVCLS.csv` (Cboe VXV, FRED).
The Bloomberg data (`data/bloomberg/`) is not published (licence).

Code: `dispersion/real_backtest.py` (real backtest), `real_market.py` (weights, ATM
vol from a surface), `correlation.py` (Cboe formula), `backtest.py` (variance swaps),
`plots.py`.
