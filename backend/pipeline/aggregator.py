import numpy as np
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def aggregate_scores(filters_dict: Dict[str, Dict[str, Any]], tick_ofi_multiplier: float = 1.0) -> Dict[str, Any]:
    logger.info("[AGGREGATION] Executing Layer 5 Aggregator")
    
    available_scores = []
    total_filters = len(filters_dict)
    
    for key, f in filters_dict.items():
        st = f.get("status")
        applicable = f.get("applicable", True)
        norm_score = f.get("normalized_score")
        if st not in ("INSUFFICIENT DATA", "UNAVAILABLE", "SECTOR_SPECIFIC", "NOT_APPLICABLE") and applicable is not False and norm_score is not None:
            try:
                score = float(norm_score) * tick_ofi_multiplier
                available_scores.append(score)
            except (ValueError, TypeError):
                pass

    available_count = len(available_scores)
    if available_count == 0:
        return {
            "anomaly_score": 0,
            "filters_available": 0,
            "filters_total": total_filters,
            "model_agreement": f"0 / {total_filters}",
            "data_confidence": 50
        }

    scores_arr = np.array(available_scores)
    
    # Conservative metric: max normalized score across available filters
    conservative_score = float(np.max(scores_arr))
    
    # Weighted average with disagreement penalty
    mean_score = float(np.mean(scores_arr))
    std_score = float(np.std(scores_arr)) / 100.0 if len(scores_arr) > 1 else 0.0
    
    weighted_score = mean_score * (1.0 + (std_score * 0.5))
    
    # Combined Final Anomaly Score (0-100 scale)
    final_score = int(round(min(100.0, max(0.0, (0.6 * conservative_score) + (0.4 * weighted_score)))))
    
    # Agreement count: filters with score <= 40 vs > 40
    elevated_count = int(np.sum(scores_arr > 35.0))
    agreement_str = f"{total_filters - elevated_count} / {total_filters}"

    confidence = round(float(min(0.98, 0.70 + (available_count / total_filters) * 0.25)), 2)

    return {
        "anomaly_score": final_score,
        "filters_available": available_count,
        "filters_total": total_filters,
        "model_agreement": agreement_str,
        "data_confidence": int(confidence * 100)
    }
