"""Implied and realised correlation, with the Cboe formula (COR3M / COR1M white paper).

    rho = (sigma_index^2 - sum w_i^2 sigma_i^2) / (sum_{i != j} w_i w_j sigma_i sigma_j)

It is the single correlation number that, put between every pair of stocks,
gives back the index vol from the stock vols.
"""
import numpy as np
import pandas as pd


def average_correlation(index_vol, stock_vols, weights):
    """Cboe formula. index_vol: Series (dates), stock_vols: DataFrame (dates x stocks), weights: Series."""
    w = weights[stock_vols.columns]
    ws = stock_vols * w                                   # w_i sigma_i
    diagonal = (ws ** 2).sum(axis=1)                      # sum w_i^2 sigma_i^2
    off_diagonal = ws.sum(axis=1) ** 2 - diagonal         # sum over i != j
    return (index_vol ** 2 - diagonal) / off_diagonal


def realised_vol(log_returns, window=21):
    """Annualised realised vol in %, measured over the NEXT `window` days (what a swap struck today pays)."""
    var = (log_returns ** 2).rolling(window).sum() * 252 / window
    return 100 * np.sqrt(var).shift(-window)


def correlation_table(prices, index, stock_iv, index_iv, weights, window=21):
    """Daily table: index and average stock implied vol, implied correlation,
    and the correlation actually realised over the next month."""
    stock_ret = np.log(prices).diff()
    index_ret = np.log(index).diff()
    rv_stocks = realised_vol(stock_ret, window)
    rv_index = realised_vol(index_ret, window)

    table = pd.DataFrame({
        "index_iv": index_iv,
        "avg_stock_iv": (stock_iv * weights).sum(axis=1),
        "implied_corr": average_correlation(index_iv, stock_iv, weights),
        "index_rv_next": rv_index,
        "avg_stock_rv_next": (rv_stocks * weights).sum(axis=1),
        "realised_corr_next": average_correlation(rv_index, rv_stocks, weights),
    })
    table["corr_premium"] = table["implied_corr"] - table["realised_corr_next"]
    return table
