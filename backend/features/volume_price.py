import pandas as pd
import numpy as np
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_volume_price_divergence(df: pd.DataFrame, window: int = 10) -> Dict[str, Any]:
    logger.info("[FILTER 4] Calculating Volume-Price Divergence")
    if df.empty or len(df) < window:
        return {
            "name": "Volume-Price Divergence",
            "value": "N/A",
            "unit": "",
            "normalized_score": 0,
            "status": "INSUFFICIENT DATA",
            "meaning": "Insufficient data to compute volume-price divergence correlation."
        }

    price_returns = df["close"].pct_change().iloc[-window:]
    volume_changes = df["volume"].pct_change().iloc[-window:]

    valid_mask = price_returns.notna() & volume_changes.notna()
    if valid_mask.sum() < 3:
        return {
            "name": "Volume-Price Divergence",
            "value": "0.00",
            "unit": "",
            "normalized_score": 0,
            "status": "NORMAL",
            "meaning": "Volume flow is aligned with price movement."
        }

    corr = np.corrcoef(price_returns[valid_mask], volume_changes[valid_mask])[0, 1]
    if np.isnan(corr):
        corr = 0.0

    # Divergence metric: if price goes up while volume plummets (negative corr), divergence is high
    divergence_value = round(float(abs(1.0 - corr) / 2.0), 2)
    norm_score = int(min(100.0, divergence_value * 100.0))

    if divergence_value < 0.3:
        status = "NORMAL"
        meaning = "Volume expansion is closely tracking price momentum. Low divergence indicates organic orderflow without volume manipulation."
    elif divergence_value < 0.6:
        status = "ELEVATED"
        meaning = "Moderate divergence detected between price momentum and trading volume, suggesting potential institutional distribution or absorption."
    else:
        status = "HIGH"
        meaning = "High volume-price divergence. Large price swings on low volume or heavy volume with zero price movement indicates anomalous orderflow."

    return {
        "name": "Volume-Price Divergence",
        "raw_value": divergence_value,
        "value": f"{divergence_value:.2f}",
        "unit": "",
        "normalized_score": norm_score,
        "status": status,
        "meaning": meaning
    }
