import pandas as pd
import numpy as np
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_ema_deviation(df: pd.DataFrame, span: int = 20) -> Dict[str, Any]:
    logger.info("[FILTER 1] Calculating EMA Deviation")
    if df.empty or len(df) < span:
        return {
            "name": "EMA Deviation",
            "value": "N/A",
            "unit": "%",
            "normalized_score": 0,
            "status": "INSUFFICIENT DATA",
            "meaning": "Historical data depth is insufficient to calculate 20-period EMA deviation."
        }

    close_series = df["close"]
    ema = close_series.ewm(span=span, adjust=False).mean()
    current_price = float(close_series.iloc[-1])
    current_ema = float(ema.iloc[-1])

    dev_pct = ((current_price - current_ema) / current_ema) * 100.0
    abs_dev = abs(dev_pct)

    # Normalize 0-100 score: 0% dev -> 0 score, 10% dev -> 100 score
    norm_score = int(min(100.0, (abs_dev / 10.0) * 100.0))

    if abs_dev < 2.0:
        status = "NORMAL"
        meaning = f"The current price is {dev_pct:+.2f}% from its 20-day EMA trend, reflecting standard price continuity."
    elif abs_dev < 5.0:
        status = "ELEVATED"
        meaning = f"The current price is {dev_pct:+.2f}% away from its 20-day EMA trend. Larger deviations indicate greater movement away from the recent trend."
    else:
        status = "HIGH"
        meaning = f"Significant price dislocation ({dev_pct:+.2f}%) from 20-day EMA trend, highlighting potential trend exhaustion or momentum breakout."

    return {
        "name": "EMA Deviation",
        "raw_value": round(dev_pct, 2),
        "value": f"{dev_pct:+.2f}%",
        "unit": "%",
        "normalized_score": norm_score,
        "status": status,
        "meaning": meaning
    }
