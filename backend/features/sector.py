"""
Sector Deviation Feature — calculates correlation between stock returns and
a benchmark. Now accepts benchmark metadata to correctly describe the comparison.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def calculate_sector_deviation(stock_df: pd.DataFrame, benchmark_df: pd.DataFrame,
                                benchmark_symbol: str = "^NSEI",
                                benchmark_type: str = "BROAD_MARKET") -> Dict[str, Any]:
    """
    Calculate return correlation between a stock and its benchmark.
    
    Args:
        stock_df: Stock OHLCV DataFrame
        benchmark_df: Benchmark OHLCV DataFrame
        benchmark_symbol: Actual benchmark symbol used
        benchmark_type: "SECTOR_INDEX" or "BROAD_MARKET"
    """
    logger.info(f"[FEATURES] Calculating {'Sector' if benchmark_type == 'SECTOR_INDEX' else 'Market'} Relative Deviation (benchmark={benchmark_symbol})")

    if stock_df.empty or benchmark_df.empty:
        return {
            "sector_deviation": "LOW",
            "correlation": 0.85,
            "benchmark_symbol": benchmark_symbol,
            "benchmark_type": benchmark_type
        }

    stock_ret = stock_df["close"].pct_change().dropna()
    benchmark_ret = benchmark_df["close"].pct_change().dropna()

    min_len = min(len(stock_ret), len(benchmark_ret))
    if min_len < 5:
        return {
            "sector_deviation": "LOW",
            "correlation": 0.85,
            "benchmark_symbol": benchmark_symbol,
            "benchmark_type": benchmark_type
        }

    s_ret = stock_ret.iloc[-min_len:]
    b_ret = benchmark_ret.iloc[-min_len:]

    corr = np.corrcoef(s_ret, b_ret)[0, 1]
    if np.isnan(corr):
        corr = 0.5

    if corr > 0.7:
        dev_level = "LOW"
    elif corr > 0.3:
        dev_level = "ELEVATED"
    else:
        dev_level = "HIGH"

    return {
        "sector_deviation": dev_level,
        "correlation": round(float(corr), 2),
        "benchmark_symbol": benchmark_symbol,
        "benchmark_type": benchmark_type
    }
