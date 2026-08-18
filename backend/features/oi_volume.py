import pandas as pd
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_oi_volume_spike_ratio(df: pd.DataFrame) -> Dict[str, Any]:
    logger.info("[FILTER 4] Calculating OI-Volume Spike Ratio")
    if df.empty or "open_interest" not in df.columns or df["open_interest"].notna().sum() < 5:
        return {
            "name": "OI-Volume Spike Ratio",
            "value": "N/A",
            "unit": "x",
            "normalized_score": 0,
            "status": "INSUFFICIENT DATA",
            "meaning": "Derivative open interest stream unavailable for this security; OI-Volume spike calculation disabled."
        }

    latest_oi_chg = abs(df["open_interest"].diff().iloc[-1])
    latest_vol = df["volume"].iloc[-1]

    if latest_vol == 0:
        ratio = 0.0
    else:
        ratio = round(float(latest_oi_chg / latest_vol), 2)

    norm_score = int(min(100.0, ratio * 25.0))

    if ratio < 1.0:
        status = "NORMAL"
        meaning = "Derivative contract volume ratio is balanced relative to spot turnover."
    elif ratio < 2.5:
        status = "ELEVATED"
        meaning = "Derivative open interest expansion moderately exceeds spot volume turnover."
    else:
        status = "HIGH"
        meaning = "Derivative open interest spikes significantly exceed spot volume, indicating prospective institutional positioning ahead of price movement."

    return {
        "name": "OI-Volume Spike Ratio",
        "raw_value": ratio,
        "value": f"{ratio:.1f}x",
        "unit": "x",
        "normalized_score": norm_score,
        "status": status,
        "meaning": meaning
    }
