import pandas as pd
import logging
from typing import Tuple, Dict, Any

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["date", "open", "high", "low", "close", "volume"]

def validate_and_clean_data(df: pd.DataFrame, symbol: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    quality_report = {
        "ohlcv": False,
        "open_interest": False,
        "delivery_data": False,
        "sector_data": False,
        "tick_data": False,
        "status": "VALID",
        "missing": []
    }

    if df is None or df.empty:
        logger.error(f"[VALIDATION] Empty dataframe for {symbol}")
        quality_report["status"] = "INSUFFICIENT_DATA"
        quality_report["missing"].append("ohlcv")
        return pd.DataFrame(), quality_report

    # Verify required columns
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        logger.error(f"[VALIDATION] Missing columns {missing_cols} for {symbol}")
        quality_report["status"] = "INSUFFICIENT_DATA"
        quality_report["missing"].extend(missing_cols)
        return pd.DataFrame(), quality_report

    # Drop NaNs and duplicates
    clean_df = df.dropna(subset=REQUIRED_COLUMNS).copy()
    clean_df.drop_duplicates(subset=["date"], inplace=True)

    # Sort chronologically
    clean_df["date"] = pd.to_datetime(clean_df["date"])
    clean_df.sort_values(by="date", ascending=True, inplace=True)
    clean_df.reset_index(drop=True, inplace=True)

    if len(clean_df) < 10:
        logger.warning(f"[VALIDATION] Insufficient historical observations ({len(clean_df)}) for {symbol}")
        quality_report["status"] = "INSUFFICIENT_DATA"
        quality_report["missing"].append("historical_depth")
        return pd.DataFrame(), quality_report

    # Mark OHLCV as available
    quality_report["ohlcv"] = True

    # Check optional fields if present
    if "open_interest" in clean_df.columns and clean_df["open_interest"].notna().sum() > 0:
        quality_report["open_interest"] = True
    else:
        quality_report["missing"].append("open_interest")

    if "delivery_volume" in clean_df.columns and clean_df["delivery_volume"].notna().sum() > 0:
        quality_report["delivery_data"] = True
    else:
        quality_report["missing"].append("delivery_data")

    logger.info(f"[VALIDATION] {symbol} data validated successfully. Observations: {len(clean_df)}")
    return clean_df, quality_report
