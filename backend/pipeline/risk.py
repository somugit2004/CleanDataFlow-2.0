import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def classify_risk_level(anomaly_score: int) -> str:
    if anomaly_score < 25:
        return "LOW"
    elif anomaly_score < 55:
        return "MODERATE"
    elif anomaly_score < 80:
        return "HIGH"
    else:
        return "CRITICAL"

def build_risk_analysis(agg_res: Dict[str, Any], sector_dev: str) -> Dict[str, Any]:
    logger.info("[RISK] Calculating overall risk score and level")
    score = agg_res["anomaly_score"]
    level = classify_risk_level(score)

    if score < 30:
        market_risk = "LOW"
        anomaly_risk = "LOW"
    elif score < 60:
        market_risk = "MODERATE"
        anomaly_risk = "HIGH" if score > 45 else "MODERATE"
    else:
        market_risk = "HIGH"
        anomaly_risk = "HIGH"

    return {
        "risk_score": score,
        "risk_level": level,
        "anomaly_score": score,
        "market_risk": market_risk,
        "anomaly_risk": anomaly_risk,
        "model_agreement": agg_res["model_agreement"],
        "sector_deviation": sector_dev,
        "data_confidence": f"{agg_res['data_confidence']}%",
        "validation_status": "PARTIAL" if agg_res["filters_available"] < agg_res["filters_total"] else "COMPLETE"
    }
