import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

FINANCIAL_SECTORS = {
    "FINANCIAL SERVICES", "FINANCIAL", "BANKING", "BANKS", 
    "INSURANCE", "NBFC", "CREDIT SERVICES", "CAPITAL MARKETS"
}

FINANCIAL_SYMBOLS = {
    "HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", 
    "BAJFINANCE", "BAJAJFINSV", "PNB", "BANKBARODA", "CANBK", 
    "INDUSINDBK", "IDFCFIRSTB", "AUBANK", "FEDERALBNK", "BANDHANBNK",
    "MUTHOOTFIN", "CHOLAFIN", "SHRIRAMFIN", "LICHSGFIN", "PFC", "REC"
}

def is_financial_institution(symbol: str, info_dict: Dict[str, Any], sector_name: Optional[str] = None) -> bool:
    clean_sym = symbol.upper().strip()
    if clean_sym in FINANCIAL_SYMBOLS:
        return True
    
    check_str = f"{sector_name or ''} {info_dict.get('sector', '')} {info_dict.get('industry', '')}".upper()
    for fin_kw in FINANCIAL_SECTORS:
        if fin_kw in check_str:
            return True
    return False

def calculate_quality_financial_health(
    symbol: str, 
    info_dict: Dict[str, Any], 
    ticker_obj: Any = None, 
    sector_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Filter 7: Quality & Financial Health
    Evaluates ROCE, Revenue CAGR, Profit CAGR, Debt/Equity, Cash Flow Quality, and Altman Z-Score.
    Special handling for financial institutions (returns SECTOR_SPECIFIC).
    """
    # 1. Financial Sector Check
    if is_financial_institution(symbol, info_dict, sector_name):
        return {
            "num": "07",
            "filter_id": 7,
            "name": "Quality & Financial Health",
            "status": "SECTOR_SPECIFIC",
            "applicable": False,
            "value": None,
            "normalized_score": None,
            "reason": "Standard non-financial leverage and cash-flow screening rules are not applicable to financial institutions.",
            "metrics": {
                "roce_pct": None,
                "revenue_cagr_3y_pct": None,
                "profit_cagr_3y_pct": None,
                "debt_to_equity": None,
                "operating_cash_flow": None,
                "net_income": None,
                "altman_z_score": None
            },
            "checks": {
                "roce": "SECTOR_SPECIFIC",
                "revenue_growth": "SECTOR_SPECIFIC",
                "profit_growth": "SECTOR_SPECIFIC",
                "debt_to_equity": "SECTOR_SPECIFIC",
                "cash_flow_quality": "SECTOR_SPECIFIC",
                "altman_z_score": "SECTOR_SPECIFIC"
            },
            "meaning": "Standard non-financial leverage and cash-flow screening rules are not applicable to financial institutions."
        }

    metrics = {
        "roce_pct": None,
        "revenue_cagr_3y_pct": None,
        "profit_cagr_3y_pct": None,
        "debt_to_equity": None,
        "operating_cash_flow": None,
        "net_income": None,
        "altman_z_score": None
    }
    
    checks = {
        "roce": "UNAVAILABLE",
        "revenue_growth": "UNAVAILABLE",
        "profit_growth": "UNAVAILABLE",
        "debt_to_equity": "UNAVAILABLE",
        "cash_flow_quality": "UNAVAILABLE",
        "altman_z_score": "UNAVAILABLE"
    }

    # 2. Debt to Equity
    d_e = info_dict.get("debtToEquity")
    if d_e is not None and isinstance(d_e, (int, float)):
        # yfinance often gives debtToEquity as percentage (e.g. 36.5 for 0.365)
        raw_de = float(d_e)
        norm_de = round(raw_de / 100.0, 2) if raw_de > 5.0 else round(raw_de, 2)
        metrics["debt_to_equity"] = norm_de
        checks["debt_to_equity"] = "PASS" if norm_de < 0.5 else "FAIL"

    # 3. Operating Cash Flow vs Net Income
    ocf = info_dict.get("operatingCashflow")
    net_inc = info_dict.get("netIncomeToCommon") or info_dict.get("earningsGrowth")
    if ocf is not None and isinstance(ocf, (int, float)):
        metrics["operating_cash_flow"] = int(ocf)
    if net_inc is not None and isinstance(net_inc, (int, float)) and not str(info_dict.get("netIncomeToCommon")).startswith("0."):
        metrics["net_income"] = int(net_inc)
    
    if metrics["operating_cash_flow"] is not None and metrics["net_income"] is not None:
        checks["cash_flow_quality"] = "PASS" if metrics["operating_cash_flow"] > metrics["net_income"] else "FAIL"

    # 4. Statements Extraction (ROCE, CAGR, Altman Z) if ticker_obj is available
    if ticker_obj is not None:
        try:
            fin = getattr(ticker_obj, "financials", None)
            bs = getattr(ticker_obj, "balance_sheet", None)
            cf = getattr(ticker_obj, "cashflow", None)

            # ROCE Calculation: EBIT / (Total Assets - Current Liabilities)
            if fin is not None and not fin.empty and bs is not None and not bs.empty:
                ebit = None
                for label in ["EBIT", "Operating Income"]:
                    if label in fin.index:
                        val = fin.loc[label].iloc[0]
                        if not type(val).__name__ == "Series" and not str(val) == "nan":
                            ebit = float(val)
                            break
                
                tot_assets = None
                if "Total Assets" in bs.index:
                    val = bs.loc["Total Assets"].iloc[0]
                    if not type(val).__name__ == "Series" and not str(val) == "nan":
                        tot_assets = float(val)

                curr_liab = None
                for label in ["Total Current Liabilities", "Current Liabilities"]:
                    if label in bs.index:
                        val = bs.loc[label].iloc[0]
                        if not type(val).__name__ == "Series" and not str(val) == "nan":
                            curr_liab = float(val)
                            break
                
                if ebit is not None and tot_assets is not None and curr_liab is not None:
                    cap_employed = tot_assets - curr_liab
                    if cap_employed > 0:
                        roce = round((ebit / cap_employed) * 100.0, 2)
                        metrics["roce_pct"] = roce
                        checks["roce"] = "PASS" if roce > 15.0 else "FAIL"

                # 3-Year Revenue CAGR Calculation
                for rev_label in ["Total Revenue", "Operating Revenue"]:
                    if rev_label in fin.index and len(fin.columns) >= 4:
                        rev_t0 = fin.loc[rev_label].iloc[0]
                        rev_t3 = fin.loc[rev_label].iloc[3]
                        if not type(rev_t0).__name__ == "Series" and not type(rev_t3).__name__ == "Series":
                            r0, r3 = float(rev_t0), float(rev_t3)
                            if r0 > 0 and r3 > 0:
                                rev_cagr = round((((r0 / r3) ** (1.0 / 3.0)) - 1.0) * 100.0, 2)
                                metrics["revenue_cagr_3y_pct"] = rev_cagr
                                checks["revenue_growth"] = "PASS" if rev_cagr > 10.0 else "FAIL"
                                break

                # 3-Year Profit CAGR Calculation
                for net_label in ["Net Income", "Net Income Common Stockholders"]:
                    if net_label in fin.index and len(fin.columns) >= 4:
                        net_t0 = fin.loc[net_label].iloc[0]
                        net_t3 = fin.loc[net_label].iloc[3]
                        if not type(net_t0).__name__ == "Series" and not type(net_t3).__name__ == "Series":
                            n0, n3 = float(net_t0), float(net_t3)
                            if n0 > 0 and n3 > 0:
                                profit_cagr = round((((n0 / n3) ** (1.0 / 3.0)) - 1.0) * 100.0, 2)
                                metrics["profit_cagr_3y_pct"] = profit_cagr
                                checks["profit_growth"] = "PASS" if profit_cagr > 12.0 else "FAIL"
                                break

                # Altman Z-Score Calculation
                # Z = 1.2*A + 1.4*B + 3.3*C + 0.6*D + 0.999*E
                wc = None
                if "Working Capital" in bs.index:
                    val = bs.loc["Working Capital"].iloc[0]
                    if not type(val).__name__ == "Series" and not str(val) == "nan":
                        wc = float(val)

                re = None
                if "Retained Earnings" in bs.index:
                    val = bs.loc["Retained Earnings"].iloc[0]
                    if not type(val).__name__ == "Series" and not str(val) == "nan":
                        re = float(val)

                tot_liab = None
                for label in ["Total Liabilities Net Minority Interest", "Total Liabilities"]:
                    if label in bs.index:
                        val = bs.loc[label].iloc[0]
                        if not type(val).__name__ == "Series" and not str(val) == "nan":
                            tot_liab = float(val)
                            break

                mkt_cap = info_dict.get("marketCap")
                sales = None
                for rev_label in ["Total Revenue", "Operating Revenue"]:
                    if rev_label in fin.index:
                        val = fin.loc[rev_label].iloc[0]
                        if not type(val).__name__ == "Series" and not str(val) == "nan":
                            sales = float(val)
                            break

                if (wc is not None and tot_assets and tot_assets > 0 and 
                    re is not None and ebit is not None and tot_liab and tot_liab > 0 and 
                    mkt_cap and sales is not None):
                    z_a = wc / tot_assets
                    z_b = re / tot_assets
                    z_c = ebit / tot_assets
                    z_d = float(mkt_cap) / tot_liab
                    z_e = sales / tot_assets
                    altman_z = round((1.2 * z_a) + (1.4 * z_b) + (3.3 * z_c) + (0.6 * z_d) + (0.999 * z_e), 2)
                    metrics["altman_z_score"] = altman_z
                    checks["altman_z_score"] = "PASS" if altman_z > 2.8 else "FAIL"

        except Exception as e:
            logger.debug(f"[QUALITY] Financial statements parsing error for {symbol}: {e}")

    # Fallback ROCE from Return on Equity / Assets if statements absent
    if metrics["roce_pct"] is None:
        roe = info_dict.get("returnOnEquity")
        if roe is not None and isinstance(roe, (int, float)):
            roe_val = round(float(roe) * 100.0, 2) if float(roe) < 2.0 else round(float(roe), 2)
            metrics["roce_pct"] = roe_val
            checks["roce"] = "PASS" if roe_val > 15.0 else "FAIL"

    # Evaluate Overall Quality Filter Result
    valid_checks = [v for v in checks.values() if v in ("PASS", "FAIL")]
    if not valid_checks:
        return {
            "num": "07",
            "filter_id": 7,
            "name": "Quality & Financial Health",
            "status": "UNAVAILABLE",
            "applicable": True,
            "value": None,
            "normalized_score": None,
            "reason": "Insufficient financial statement data to calculate Quality & Financial Health metrics.",
            "metrics": metrics,
            "checks": checks,
            "meaning": "Financial statement metrics unavailable from data provider."
        }

    pass_count = sum(1 for v in valid_checks if v == "PASS")
    fail_count = sum(1 for v in valid_checks if v == "FAIL")
    score_pct = round((pass_count / len(valid_checks)) * 100.0, 1)
    
    if pass_count > 0 and fail_count > 0:
        status_str = "PARTIAL"
    elif pass_count > 0 and fail_count == 0:
        status_str = "PASS"
    elif pass_count == 0 and fail_count > 0:
        status_str = "FAIL"
    else:
        status_str = "UNAVAILABLE"

    # Anomaly/Risk normalized score (0-100 scale where lower is lower risk)
    norm_score = round(100.0 - score_pct, 1)

    return {
        "num": "07",
        "filter_id": 7,
        "name": "Quality & Financial Health",
        "status": status_str,
        "applicable": True,
        "value": score_pct,
        "normalized_score": norm_score,
        "reason": f"Passed {pass_count} of {len(valid_checks)} evaluated quality checks ({score_pct}%).",
        "metrics": metrics,
        "checks": checks,
        "meaning": f"Passed {pass_count}/{len(valid_checks)} fundamental quality & health checks."
    }
