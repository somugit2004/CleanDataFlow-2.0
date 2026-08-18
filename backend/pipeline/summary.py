import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def generate_anomaly_summary(symbol: str, filters_dict: Dict[str, Dict[str, Any]], risk_level: str) -> str:
    logger.info(f"[SUMMARY] Generating rule-based anomaly summary for {symbol}")
    
    elevated_filters = []
    high_filters = []

    for name, f in filters_dict.items():
        st = f.get("status")
        fname = f.get("name", name)
        if st == "ELEVATED":
            elevated_filters.append(fname)
        elif st == "HIGH":
            high_filters.append(fname)

    if risk_level == "LOW":
        return f"Price and volume activity for {symbol} remain within historical baseline norms. No abnormal pattern dislocations detected across active quantitative models."
    elif risk_level == "MODERATE":
        if elevated_filters or high_filters:
            flag_str = ", ".join(high_filters + elevated_filters)
            return f"Price and volume behaviour shows moderate deviation from historical and sector patterns. Key indicators ({flag_str}) show elevated signals, resulting in a moderate anomaly risk."
        return f"Price and volume behaviour shows moderate deviation from historical and sector patterns. Several indicators remain within normal ranges, resulting in a moderate anomaly risk."
    elif risk_level == "HIGH":
        flag_str = ", ".join(high_filters + elevated_filters)
        return f"Multiple quantitative models ({flag_str}) flag high structural divergence. Significant price-volume anomaly risk detected for {symbol} across rolling time-series windows."
    else:
        return f"CRITICAL ANOMALY ALERT: Severe multi-model divergence detected across derivative open interest, neural reconstruction error, and temporal sequence models for {symbol}."
