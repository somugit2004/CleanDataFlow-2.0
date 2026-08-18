"""
Indices API — endpoints for Indian market indices, constituent stocks, breadth insights, and historical performance charts.
"""

import re
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from backend.data.index_universe import index_universe

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/indices", tags=["Indices"])

INDEX_SYMBOL_REGEX = re.compile(r"^[A-Za-z0-9\-\.\^]{1,30}$")
VALID_TIMEFRAMES = {"30d", "3mo", "6mo", "1y", "3y", "5y"}


@router.get("")
def list_indices(q: Optional[str] = None):
    """Returns list of major Indian/NSE broad-market and sector indices."""
    clean_q = q.strip()[:100] if q else None
    indices_list = index_universe.list_indices(search=clean_q)
    return {
        "count": len(indices_list),
        "indices": indices_list,
        "source": "YFINANCE"
    }


@router.get("/{index_symbol}")
def get_index_details(index_symbol: str, timeframe: str = "1y"):
    """Returns detailed index metrics, breadth insights, and historical price history for charting."""
    clean_sym = index_symbol.strip()
    if not INDEX_SYMBOL_REGEX.match(clean_sym):
        raise HTTPException(status_code=400, detail="Invalid index symbol format.")

    clean_tf = timeframe.strip().lower()
    if clean_tf not in VALID_TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"Invalid timeframe '{timeframe}'. Supported timeframes: {', '.join(sorted(VALID_TIMEFRAMES))}")

    details = index_universe.get_index_details(clean_sym, timeframe=clean_tf)
    if not details:
        raise HTTPException(status_code=404, detail=f"Index '{clean_sym}' not found in official indices directory.")
    return details


@router.get("/{index_symbol}/constituents")
def get_index_constituents(index_symbol: str, q: Optional[str] = None):
    """Returns constituent equities for a specified index with real quotes."""
    clean_sym = index_symbol.strip()
    if not INDEX_SYMBOL_REGEX.match(clean_sym):
        raise HTTPException(status_code=400, detail="Invalid index symbol format.")

    clean_q = q.strip()[:100] if q else None
    constituents = index_universe.get_index_constituents(clean_sym, search=clean_q)
    return {
        "index_symbol": clean_sym.upper(),
        "count": len(constituents),
        "constituents": constituents,
        "source": "YFINANCE"
    }
