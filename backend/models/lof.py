import pandas as pd
import numpy as np
import logging
from typing import Dict, Any
from sklearn.neighbors import LocalOutlierFactor
from sklearn.ensemble import IsolationForest

logger = logging.getLogger(__name__)

def clean_features(df: pd.DataFrame) -> np.ndarray:
    feat = df[["open", "high", "low", "close", "volume"]].pct_change().dropna()
    feat = feat.replace([np.inf, -np.inf], np.nan).dropna()
    return feat.values

class UnsupervisedAnomalyDetector:
    def __init__(self):
        logger.info("[MODEL] Initializing LOF & Isolation Forest Anomaly Detectors")

    def predict_lof(self, df: pd.DataFrame) -> Dict[str, Any]:
        logger.info("[FILTER 6] Running Local Outlier Factor (LOF)")
        features = clean_features(df) if not df.empty else np.array([])
        
        if len(features) < 10:
            return {
                "name": "Local Outlier Factor (LOF)",
                "raw_value": 1.00,
                "value": "1.00",
                "unit": "",
                "normalized_score": 0,
                "status": "NORMAL",
                "meaning": "Density-based anomaly detection shows local density comparable to surrounding price-volume clusters."
            }

        try:
            lof = LocalOutlierFactor(n_neighbors=min(10, len(features)-1), novelty=False)
            lof.fit(features)
            negative_factor = -lof.negative_outlier_factor_[-1]
            lof_score = round(float(negative_factor), 2)
        except Exception as e:
            logger.warning(f"[FILTER 6] LOF fitting warning: {e}")
            lof_score = 1.00

        norm_score = int(min(100.0, max(0.0, (lof_score - 1.0) * 100.0)))

        if lof_score <= 1.2:
            status = "NORMAL"
            meaning = "Density-based anomaly detection shows local density comparable to surrounding price-volume clusters."
        elif lof_score <= 1.5:
            status = "ELEVATED"
            meaning = "Local density deviation observed; price-volume cluster shows minor isolation from baseline density."
        else:
            status = "HIGH"
            meaning = "Significant density-based outlier score; instrument price-volume state is isolated from surrounding clusters."

        return {
            "name": "Local Outlier Factor (LOF)",
            "raw_value": lof_score,
            "value": f"{lof_score:.2f}",
            "unit": "",
            "normalized_score": norm_score,
            "status": status,
            "meaning": meaning
        }

    def predict_isolation_forest(self, df: pd.DataFrame) -> Dict[str, Any]:
        logger.info("[FILTER 7] Running Isolation Forest")
        features = clean_features(df) if not df.empty else np.array([])
        
        if len(features) < 10:
            return {
                "name": "Isolation Forest",
                "raw_value": 0.10,
                "value": "0.10",
                "unit": "",
                "normalized_score": 0,
                "status": "NORMAL",
                "meaning": "Tree isolation path length is within standard expectation."
            }

        try:
            iso = IsolationForest(n_estimators=50, random_state=42)
            iso.fit(features)
            score = iso.decision_function(features)[-1]
            iso_score = round(float(score), 2)
        except Exception as e:
            logger.warning(f"[FILTER 7] Isolation Forest fitting warning: {e}")
            iso_score = 0.10

        norm_score = int(min(100.0, max(0.0, (-iso_score + 0.2) * 150.0)))

        if iso_score >= 0.0:
            status = "NORMAL"
            meaning = "Tree isolation path length is within standard expectation."
        elif iso_score >= -0.2:
            status = "ELEVATED"
            meaning = "Tree isolation path length is shorter than average, flagging minor outlier characteristics in multi-dimensional feature space."
        else:
            status = "HIGH"
            meaning = "Extremely short isolation tree path length; observation isolated rapidly across decision splits."

        return {
            "name": "Isolation Forest",
            "raw_value": iso_score,
            "value": f"{iso_score:.2f}",
            "unit": "",
            "normalized_score": norm_score,
            "status": status,
            "meaning": meaning
        }
