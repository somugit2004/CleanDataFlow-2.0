import re
from fastapi import APIRouter, HTTPException, Query
from typing import List
from backend.data.stock_universe import stock_universe
from backend.data.yfinance_provider import YFinanceProvider

router = APIRouter()
provider = YFinanceProvider()

SYMBOL_REGEX = re.compile(r"^[A-Za-z0-9\-\.]{1,30}$")

@router.get("/watchlist/quotes")
def get_watchlist_quotes(symbols: str = Query(..., description="Comma separated symbol list, e.g. RELIANCE,TCS,INFY")):
    if not symbols or not symbols.strip():
        raise HTTPException(status_code=400, detail="Symbols parameter is required.")

    clean_str = symbols.strip()[:1000]
    sym_list = [s.strip().upper() for s in clean_str.split(",") if s.strip() and SYMBOL_REGEX.match(s.strip().upper())]
    
    # Cap to max 50 symbols per batch
    sym_list = sym_list[:50]
    results = []
    
    for sym in sym_list:
        master = stock_universe.get_stock_by_symbol(sym)
        info = provider.get_stock_info(sym)
        
        results.append({
            "symbol": sym,
            "company_name": master["company_name"] if master else sym,
            "price": info.get("last_price", 0.0),
            "change": info.get("change", 0.0),
            "change_pct": info.get("change_pct", 0.0),
            "volume": info.get("volume", 0),
            "source": info.get("source", "YFINANCE"),
            "data_status": info.get("data_status", "LATEST_AVAILABLE")
        })

    return {
        "count": len(results),
        "watchlist": results
    }
