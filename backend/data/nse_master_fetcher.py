"""
NSE Equity Master Fetcher — downloads and parses the official NSE
"Securities Available for Trading — Equity" CSV.

Source: https://archives.nseindia.com/content/equities/EQUITY_L.csv

IMPORTANT:
- This module provides the STOCK UNIVERSE (symbol, company name, ISIN, series).
- It does NOT provide sector/industry classification — the NSE CSV has no sector column.
- Sector/industry metadata is handled separately by sector_cache.py using yfinance.
"""

import os
import csv
import io
import json
import logging
import datetime
import requests
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

OFFICIAL_NSE_EQUITY_CSV_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
LOCAL_CSV_PATH = os.path.join(os.path.dirname(__file__), "EQUITY_L.csv")
LOCAL_JSON_CACHE = os.path.join(os.path.dirname(__file__), "nse_equity_master.json")


def fetch_and_parse_nse_equity_master() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Downloads the official NSE EQUITY_L.csv and parses all active EQ-series securities.
    
    Returns:
        Tuple of (securities_list, metadata_dict)
        
    Each security dict contains:
        symbol, company_name, series, isin, exchange, instrument_status,
        listing_date, face_value
        
    Sector/industry fields are set to null — they are populated separately
    by the sector_cache module using yfinance metadata.
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5'
    }

    raw_csv_text = None
    source_used = OFFICIAL_NSE_EQUITY_CSV_URL

    logger.info(f"[NSE MASTER] Fetching official NSE equity master CSV from {OFFICIAL_NSE_EQUITY_CSV_URL}")
    try:
        session = requests.Session()
        session.get("https://www.nseindia.com", headers=headers, timeout=5)
        res = session.get(OFFICIAL_NSE_EQUITY_CSV_URL, headers=headers, timeout=10)
        if res.status_code == 200 and "SYMBOL" in res.text:
            raw_csv_text = res.text
            try:
                with open(LOCAL_CSV_PATH, "w", encoding="utf-8") as f:
                    f.write(raw_csv_text)
                logger.info(f"[NSE MASTER] Successfully downloaded fresh EQUITY_L.csv ({len(raw_csv_text)} bytes)")
            except Exception as w_err:
                logger.warning(f"[NSE MASTER] Could not cache EQUITY_L.csv to disk ({w_err}), continuing in memory.")
    except Exception as e:
        logger.warning(f"[NSE MASTER] Direct fetch failed ({e}). Attempting local cached CSV.")

    if not raw_csv_text and os.path.exists(LOCAL_CSV_PATH):
        source_used = f"LOCAL_CACHE ({LOCAL_CSV_PATH})"
        try:
            with open(LOCAL_CSV_PATH, "r", encoding="utf-8") as f:
                raw_csv_text = f.read()
        except Exception as r_err:
            logger.warning(f"[NSE MASTER] Failed to read local CSV cache: {r_err}")

    if not raw_csv_text:
        try:
            from backend.data.nse_equity_master import NSE_BROAD_EQUITY_MASTER
            securities = []
            for bm in NSE_BROAD_EQUITY_MASTER:
                securities.append({
                    "symbol": bm["symbol"],
                    "company_name": bm.get("company_name", bm["symbol"]),
                    "series": bm.get("series", "EQ"),
                    "isin": bm.get("isin", ""),
                    "exchange": "NSE",
                    "instrument_status": "ACTIVE",
                    "sector": None,
                    "industry": None,
                    "sector_source": None,
                    "listing_date": "",
                    "face_value": ""
                })
            tz_kolkata = ZoneInfo("Asia/Kolkata")
            now_ist = datetime.datetime.now(tz_kolkata).isoformat()
            metadata = {
                "source_url": OFFICIAL_NSE_EQUITY_CSV_URL,
                "source_used": "FALLBACK_BROAD_MASTER",
                "last_updated_at": now_ist,
                "total_active_equities": len(securities),
                "exchange": "NSE",
                "segment": "EQUITY",
                "sector_classification_note": "Sector/industry metadata from yfinance sector_cache."
            }
            return securities, metadata
        except Exception:
            raise RuntimeError("Failed to retrieve official NSE equity master CSV from network or local cache.")

    reader = csv.DictReader(io.StringIO(raw_csv_text))
    securities = []

    for row in reader:
        row_clean = {k.strip(): v.strip() for k, v in row.items() if k}
        symbol = row_clean.get("SYMBOL", "").strip().upper()
        series = row_clean.get("SERIES", "").strip().upper()
        company_name = row_clean.get("NAME OF COMPANY", "").strip()
        isin = row_clean.get("ISIN NUMBER", "").strip()
        listing_date = row_clean.get("DATE OF LISTING", "").strip()
        face_value = row_clean.get("FACE VALUE", "").strip()

        if symbol and series == "EQ":
            securities.append({
                "symbol": symbol,
                "company_name": company_name,
                "series": series,
                "isin": isin,
                "exchange": "NSE",
                "instrument_status": "ACTIVE",
                "sector": None,          # Populated by sector_cache.py
                "industry": None,        # Populated by sector_cache.py
                "sector_source": None,   # Populated by sector_cache.py
                "listing_date": listing_date,
                "face_value": face_value
            })

    existing_symbols = {s["symbol"] for s in securities}
    try:
        from backend.data.nse_equity_master import NSE_BROAD_EQUITY_MASTER
        for bm in NSE_BROAD_EQUITY_MASTER:
            sym = bm["symbol"]
            if sym not in existing_symbols:
                securities.append({
                    "symbol": sym,
                    "company_name": bm.get("company_name", sym),
                    "series": bm.get("series", "EQ"),
                    "isin": bm.get("isin", ""),
                    "exchange": "NSE",
                    "instrument_status": "ACTIVE",
                    "sector": None,
                    "industry": None,
                    "sector_source": None,
                    "listing_date": "",
                    "face_value": ""
                })
                existing_symbols.add(sym)
    except Exception as ex:
        logger.warning(f"[NSE MASTER] Failed to merge broad equity master: {ex}")

    tz_kolkata = ZoneInfo("Asia/Kolkata")
    now_ist = datetime.datetime.now(tz_kolkata).isoformat()

    metadata = {
        "source_url": OFFICIAL_NSE_EQUITY_CSV_URL,
        "source_used": source_used,
        "last_updated_at": now_ist,
        "total_active_equities": len(securities),
        "exchange": "NSE",
        "segment": "EQUITY",
        "sector_classification_note": "Sector/industry metadata is NOT provided by the NSE CSV. It is sourced separately from yfinance (Yahoo Finance / Morningstar) via sector_cache.py."
    }

    cache_payload = {
        "metadata": metadata,
        "securities": securities
    }

    try:
        with open(LOCAL_JSON_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache_payload, f, indent=2)
    except Exception as j_err:
        logger.warning(f"[NSE MASTER] Could not save json cache to disk: {j_err}")

    logger.info(f"[NSE MASTER] Processed {len(securities)} active NSE EQ equity securities.")
    return securities, metadata
