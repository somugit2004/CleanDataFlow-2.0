import logging
import pandas as pd
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_price_momentum(stock_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Filter 9: Price Momentum / Trend Guard
    Evaluates:
      1. Price > 200-Day SMA
      2. 50-Day SMA > 200-Day SMA
    Requires at least 200 daily OHLCV rows.
    """
    if stock_df.empty or len(stock_df) < 200 or "close" not in stock_df.columns:
        return {
            "num": "09",
            "filter_id": 9,
            "name": "Price Momentum / Trend Guard",
            "status": "UNAVAILABLE",
            "applicable": True,
            "value": None,
            "normalized_score": None,
            "reason": "Insufficient historical OHLCV data to calculate 50-day and 200-day moving averages.",
            "metrics": {
                "price": round(float(stock_df["close"].iloc[-1]), 2) if (not stock_df.empty and "close" in stock_df.columns) else None,
                "sma_50": round(float(stock_df["close"].tail(50).mean()), 2) if (not stock_df.empty and len(stock_df) >= 50) else None,
                "sma_200": None,
                "distance_from_sma200_pct": None
            },
            "checks": {
                "price_above_sma200": "UNAVAILABLE",
                "sma50_above_sma200": "UNAVAILABLE"
            },
            "meaning": "Historical OHLCV series contains fewer than 200 daily observations."
        }

    closes = stock_df["close"].values
    curr_price = round(float(closes[-1]), 2)
    sma_50 = round(float(closes[-50:].mean()), 2)
    sma_200 = round(float(closes[-200:].mean()), 2)

    dist_pct = round(((curr_price - sma_200) / sma_200) * 100.0, 2)

    check_price = "PASS" if curr_price > sma_200 else "FAIL"
    check_sma50 = "PASS" if sma_50 > sma_200 else "FAIL"

    is_pass = (check_price == "PASS" and check_sma50 == "PASS")
    status_str = "PASS" if is_pass else "FAIL"
    norm_score = 10.0 if is_pass else 85.0 # Low risk if pass, high risk if structurally declining

    if is_pass:
        meaning_str = f"Price (₹{curr_price:,.2f}) and 50-day SMA (₹{sma_50:,.2f}) are above 200-day SMA (₹{sma_200:,.2f})."
    else:
        meaning_str = f"Price (₹{curr_price:,.2f}) or 50-day SMA (₹{sma_50:,.2f}) is below 200-day SMA (₹{sma_200:,.2f})."

    return {
        "num": "09",
        "filter_id": 9,
        "name": "Price Momentum / Trend Guard",
        "status": status_str,
        "applicable": True,
        "value": "BULLISH" if is_pass else "BEARISH",
        "normalized_score": norm_score,
        "trend": "BULLISH" if is_pass else "BEARISH",
        "reason": f"Price vs SMA200: {check_price}, SMA50 vs SMA200: {check_sma50}",
        "metrics": {
            "price": curr_price,
            "sma_50": sma_50,
            "sma_200": sma_200,
            "distance_from_sma200_pct": dist_pct
        },
        "checks": {
            "price_above_sma200": check_price,
            "sma50_above_sma200": check_sma50
        },
        "meaning": meaning_str
    }
