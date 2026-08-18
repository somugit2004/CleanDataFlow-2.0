"""
Stocks API — endpoints for stock universe, quotes, sector listing, and sector metadata.
"""

import re
import time
import logging
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List, Dict, Any
from backend.data.stock_universe import stock_universe
from backend.data.sector_cache import sector_cache
from backend.data.yfinance_provider import YFinanceProvider

logger = logging.getLogger(__name__)

router = APIRouter()
provider = YFinanceProvider()

QUOTE_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 60.0  # 60-second quote cache to prevent hammering yfinance
SYMBOL_REGEX = re.compile(r"^[A-Za-z0-9\-\.]{1,30}$")


def get_cached_or_fresh_quote(symbol: str) -> Dict[str, Any]:
    now = time.time()
    clean_sym = symbol.strip().upper()
    if clean_sym in QUOTE_CACHE:
        cached_entry = QUOTE_CACHE[clean_sym]
        if now - cached_entry["cached_at"] < CACHE_TTL_SECONDS:
            return cached_entry["data"]

    info = provider.get_stock_info(clean_sym)
    QUOTE_CACHE[clean_sym] = {
        "cached_at": now,
        "data": info
    }
    return info


@router.get("/stocks/master-info")
def get_master_info():
    """Returns NSE master universe metadata and sector cache statistics."""
    meta = stock_universe.get_metadata()
    cache_stats = sector_cache.get_cache_stats()
    return {
        "source_url": meta.get("source_url", "https://archives.nseindia.com/content/equities/EQUITY_L.csv"),
        "source_used": meta.get("source_used", "NSE_OFFICIAL_EQUITY_L_CSV"),
        "last_updated_at": meta.get("last_updated_at"),
        "total_active_equities": stock_universe.count(),
        "exchange": "NSE",
        "segment": "EQUITY",
        "sector_classification": {
            "source": "YFINANCE (Yahoo Finance / Morningstar)",
            "note": "Sector/industry metadata is third-party classification, NOT official NSE data.",
            "cache_stats": cache_stats
        }
    }


@router.get("/sectors")
def list_sectors():
    """Returns dynamically derived sectors from cached yfinance metadata."""
    sectors = stock_universe.get_all_sectors()
    return {
        "count": len(sectors),
        "sectors": sectors,
        "sector_source": "YFINANCE",
        "note": "Sectors are derived from Yahoo Finance / Morningstar classification, not official NSE sector data."
    }


@router.get("/stocks/enrich-sectors")
def enrich_sectors(
    limit: Optional[int] = Query(50, ge=1, le=200),
    delay_ms: Optional[int] = Query(400, ge=200, le=2000)
):
    """
    Trigger batch sector enrichment for stocks that don't have cached sector data.
    Rate-limited to prevent hammering yfinance.
    """
    all_stocks = stock_universe.get_all_stocks()
    unenriched = []
    for s in all_stocks:
        info = sector_cache.get_sector_info(s["symbol"])
        if info.get("cache_status") in ("MISS", "STALE"):
            unenriched.append(s["symbol"])
    
    batch = unenriched[:limit]
    if not batch:
        return {
            "message": "All stocks already have cached sector metadata.",
            "stats": sector_cache.get_cache_stats()
        }

    stats = sector_cache.enrich_batch(batch, delay=delay_ms / 1000.0)
    return {
        "message": f"Enriched {stats['enriched']} securities with sector metadata.",
        "remaining_unenriched": len(unenriched) - len(batch),
        "stats": stats,
        "cache_stats": sector_cache.get_cache_stats()
    }


@router.get("/stocks")
def list_stocks(
    sector: Optional[str] = None,
    q: Optional[str] = None,
    limit: Optional[int] = Query(100, ge=1, le=500),
    page: Optional[int] = Query(1, ge=1, le=10000)
):
    clean_q = q.strip()[:100] if q else None
    clean_sec = sector.strip()[:50] if sector else None

    master_stocks = stock_universe.get_all_stocks(sector=clean_sec, search=clean_q)
    total_count = len(master_stocks)

    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    subset = master_stocks[start_idx:end_idx]

    results = []
    for s in subset:
        quote = get_cached_or_fresh_quote(s["symbol"])
        has_valid_quote = quote.get("data_status") != "UNAVAILABLE" and (quote.get("last_price") or 0) > 0

        results.append({
            "symbol": s["symbol"],
            "company_name": s["company_name"],
            "series": s["series"],
            "isin": s.get("isin", ""),
            "exchange": s["exchange"],
            "sector": s.get("sector"),              # null if unavailable
            "industry": s.get("industry"),            # null if unavailable
            "sector_source": s.get("sector_source", "UNAVAILABLE"),
            "price": quote.get("last_price") if has_valid_quote else None,
            "change": quote.get("change", 0.0) if has_valid_quote else 0.0,
            "change_pct": quote.get("change_pct", 0.0) if has_valid_quote else 0.0,
            "volume": quote.get("volume", 0) if has_valid_quote else 0,
            "source": quote.get("source", "YFINANCE"),
            "data_status": "LATEST_AVAILABLE" if has_valid_quote else "UNAVAILABLE"
        })

    meta = stock_universe.get_metadata()
    return {
        "universe_master_source": meta.get("source_url"),
        "total_universe_equities": stock_universe.count(),
        "filtered_count": total_count,
        "count": total_count,
        "page": page,
        "limit": limit,
        "returned_count": len(results),
        "stocks": results
    }


@router.get("/stock/{symbol}")
def get_stock_detail(symbol: str):
    clean_sym = symbol.strip().upper()
    if not SYMBOL_REGEX.match(clean_sym):
        raise HTTPException(status_code=400, detail="Invalid stock symbol format.")

    master = stock_universe.get_stock_by_symbol(clean_sym)
    quote = get_cached_or_fresh_quote(clean_sym)

    if not master and quote.get("data_status") == "UNAVAILABLE":
        raise HTTPException(status_code=404, detail=f"Stock {clean_sym} not found in official NSE equity master")

    has_valid_quote = quote.get("data_status") != "UNAVAILABLE" and (quote.get("last_price") or 0) > 0

    return {
        "symbol": clean_sym,
        "company_name": master["company_name"] if master else clean_sym,
        "series": master["series"] if master else "EQ",
        "isin": master.get("isin", "") if master else "",
        "exchange": "NSE",
        "sector": master.get("sector") if master else None,
        "industry": master.get("industry") if master else None,
        "sector_source": master.get("sector_source", "UNAVAILABLE") if master else "UNAVAILABLE",
        "price": quote.get("last_price") if has_valid_quote else None,
        "previous_close": quote.get("previous_close") if has_valid_quote else None,
        "change": quote.get("change", 0.0) if has_valid_quote else 0.0,
        "change_pct": quote.get("change_pct", 0.0) if has_valid_quote else 0.0,
        "volume": quote.get("volume", 0) if has_valid_quote else 0,
        "source": quote.get("source", "YFINANCE"),
        "data_status": "LATEST_AVAILABLE" if has_valid_quote else "UNAVAILABLE",
        "fetch_timestamp": quote.get("fetch_timestamp")
    }
