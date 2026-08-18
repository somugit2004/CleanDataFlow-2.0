import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def calculate_valuation_safety(info_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Filter 8: Valuation Safety
    Primary metric: PEG Ratio (Pass if 0 < PEG <= 2.0, Fail if PEG > 2.0, Unavailable if PEG <= 0 or missing).
    Exposes P/E, EV/EBITDA, Price/FCF when available.
    """
    peg = info_dict.get("pegRatio")
    pe = info_dict.get("trailingPE") or info_dict.get("forwardPE")
    ev_ebitda = info_dict.get("enterpriseToEbitda")
    
    # Calculate Price / FCF if market cap and free cash flow exist
    mkt_cap = info_dict.get("marketCap")
    fcf = info_dict.get("freeCashflow")
    p_fcf = None
    if mkt_cap and fcf and isinstance(mkt_cap, (int, float)) and isinstance(fcf, (int, float)) and fcf > 0:
        p_fcf = round(float(mkt_cap) / float(fcf), 2)
    elif info_dict.get("priceToFreeCashflows") and isinstance(info_dict.get("priceToFreeCashflows"), (int, float)):
        p_fcf = round(float(info_dict["priceToFreeCashflows"]), 2)

    metrics = {
        "peg_ratio": round(float(peg), 2) if (peg is not None and isinstance(peg, (int, float))) else None,
        "pe_ratio": round(float(pe), 2) if (pe is not None and isinstance(pe, (int, float))) else None,
        "ev_to_ebitda": round(float(ev_ebitda), 2) if (ev_ebitda is not None and isinstance(ev_ebitda, (int, float))) else None,
        "price_to_fcf": p_fcf
    }

    # Evaluate PEG ratio
    peg_val = metrics["peg_ratio"]
    if peg_val is None or peg_val <= 0:
        return {
            "num": "08",
            "filter_id": 8,
            "name": "Valuation Safety",
            "status": "UNAVAILABLE",
            "applicable": True,
            "value": None,
            "normalized_score": None,
            "reason": "PEG ratio is unavailable or non-positive (<= 0).",
            "metrics": metrics,
            "meaning": "PEG ratio measurement unavailable from market data feed."
        }

    if peg_val <= 2.0:
        status_str = "PASS"
        norm_score = 15.0 # Low risk
        meaning_str = f"PEG ratio of {peg_val} is within safe valuation limit (<= 2.0)."
    else:
        status_str = "FAIL"
        norm_score = 80.0 # High valuation risk
        meaning_str = f"PEG ratio of {peg_val} exceeds safe valuation threshold (2.0)."

    return {
        "num": "08",
        "filter_id": 8,
        "name": "Valuation Safety",
        "status": status_str,
        "applicable": True,
        "value": peg_val,
        "normalized_score": norm_score,
        "reason": f"PEG Ratio = {peg_val} ({'PASS' if peg_val <= 2.0 else 'FAIL'})",
        "metrics": metrics,
        "meaning": meaning_str
    }
