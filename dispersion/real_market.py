"""Real-market helpers: market-cap weights and constant-maturity ATM vol from a Bloomberg surface.

The raw Bloomberg numbers stay in data/bloomberg/ and are not published (licence).
"""
import numpy as np
import pandas as pd

# Approximate shares outstanding (billions, all share classes), used for market-cap weights
SHARES = {"AAPL": 14.8, "MSFT": 7.43, "NVDA": 24.3, "AMZN": 10.7, "GOOGL": 12.1,
          "META": 2.52, "AVGO": 4.73, "TSLA": 3.22, "JPM": 2.75, "LLY": 0.95}


def atm_vol(surface, name, valuation_date, days=91):
    """ATM implied vol (in %) at a constant maturity, e.g. 3 months.

    Linear interpolation of total variance (vol^2 x time) between the two listed
    expiries around the target date, the usual way to interpolate in time.
    """
    s = surface[surface["name"] == name].sort_values("expiry")
    t = (s["expiry"] - pd.Timestamp(valuation_date)).dt.days / 365
    total_var = (s["atm_vol"] / 100) ** 2 * t
    target = days / 365
    var = np.interp(target, t, total_var)
    return 100 * np.sqrt(var / target)


def cap_weights(prices_on_day):
    """Market-cap weights of the 10 stocks on one day (price x shares outstanding)."""
    caps = pd.Series({k: prices_on_day[k] * v for k, v in SHARES.items()})
    return caps / caps.sum()
