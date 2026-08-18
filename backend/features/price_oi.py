import pandas as pd
import numpy as np
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_price_oi_divergence(df: pd.DataFrame) -> Dict[str, Any]:
    logger.info("[FILTER 3] Calculating Price-OI Divergence")
    if df.empty or "open_interest" not in df.columns or df["open_interest"].notna().sum() < 5:
        return {
            "name": "Price-OI Divergence",
            "value": "N/A",
            "unit": "",
            "normalized_score": 0,
            "status": "INSUFFICIENT DATA",
            "meaning": "Open interest feed is not provided for this instrument; skipping Price-OI divergence computation."
        }

    price_chg = df["close"].pct_change().iloc[-5:].mean()
    oi_chg = df["open_interest"].pct_change().iloc[-5:].mean()

    div_val = round(float(abs(oi_chg - price_chg)), 2)
    norm_score = int(min(100.0, div_val * 50.0))

    if div_val < 0.5:
        status = "NORMAL"
        meaning = "Open interest buildup is synchronized with spot price movements."
    elif div_val < 1.5:
        status = "ELEVATED"
        meaning = "Open interest is growing faster than spot price, signalling aggressive derivative positioning and potential leverage accumulation."
    else:
        status = "HIGH"
        meaning = "Extreme divergence between derivative open interest and spot price action, flagging potential speculative short squeeze or distribution."

    return {
        "name": "Price-OI Divergence",
        "raw_value": div_val,
        "value": f"{div_val:.2f}",
        "unit": "",
        "normalized_score": norm_score,
        "status": status,
        "meaning": meaning
    }
