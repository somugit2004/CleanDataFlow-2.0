"""
Official NSE Indices Data Provider — manages broad-market and sector index definitions,
constituents, index quotes via yfinance, historical series, and breadth calculation.
"""

import logging
from typing import List, Dict, Any, Optional
from backend.data.yfinance_provider import YFinanceProvider
from backend.data.stock_universe import stock_universe

logger = logging.getLogger(__name__)

INDEX_REGISTRY: List[Dict[str, Any]] = [
    {
        "symbol": "^NSEI",
        "code": "NIFTY50",
        "name": "NIFTY 50",
        "type": "BROAD_MARKET",
        "description": "Primary benchmark index of the 50 largest and most liquid Indian equities on the National Stock Exchange.",
        "constituents": [
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "TATAMOTORS", "SBIN", "BHARTIARTL", "ITC", "LT",
            "AXISBANK", "KOTAKBANK", "HINDUNILVR", "ASIANPAINT", "MARUTI", "SUNPHARMA", "TITAN", "BAJFINANCE",
            "BAJAJFINSV", "ULTRACEMCO", "NTPC", "ONGC", "POWERGRID", "JSWSTEEL", "TATASTEEL", "COALINDIA",
            "HCLTECH", "WIPRO", "TECHM", "LTIM", "GRASIM", "HEROMOTOCO", "EICHERMOT", "M&M", "BPCL", "IOC",
            "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "DIVISLAB", "DRREDDY", "CIPLA", "TATACONSUM", "BRITANNIA",
            "NESTLEIND", "SBILIFE", "HDFCLIFE", "BAJAJ-AUTO", "INDUSINDBK", "SHRIRAMFIN"
        ]
    },
    {
        "symbol": "^CNXIT",
        "code": "NIFTYIT",
        "name": "NIFTY IT",
        "type": "SECTOR",
        "description": "Sector benchmark capturing Indian technology, software services, and IT consulting enterprises.",
        "constituents": [
            "TCS", "INFY", "WIPRO", "HCLTECH", "TECHM", "LTIM", "PERSISTENT", "COFORGE", "MPHASIS", "LTTS"
        ]
    },
    {
        "symbol": "^NSEBANK",
        "code": "NIFTYBANK",
        "name": "NIFTY BANK",
        "type": "SECTOR",
        "description": "Sector index comprising the most liquid public and private Indian banking institutions.",
        "constituents": [
            "HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "BANKBARODA", "PNB", "IDFCFIRSTB", "AUBANK", "FEDERALBNK", "BANDHANBNK"
        ]
    },
    {
        "symbol": "^CNXAUTO",
        "code": "NIFTYAUTO",
        "name": "NIFTY AUTO",
        "type": "SECTOR",
        "description": "Sector benchmark tracking Indian automobile manufacturers and auto component suppliers.",
        "constituents": [
            "TATAMOTORS", "MARUTI", "M&M", "HEROMOTOCO", "EICHERMOT", "BAJAJ-AUTO", "BHARATFORG", "TVSMOTOR", "ASHOKLEY", "BALKRISIND", "TIINDIA", "MRF"
        ]
    },
    {
        "symbol": "^CNXPHARMA",
        "code": "NIFTYPHARMA",
        "name": "NIFTY PHARMA",
        "type": "SECTOR",
        "description": "Sector benchmark measuring performance of Indian pharmaceutical and healthcare enterprises.",
        "constituents": [
            "SUNPHARMA", "CIPLA", "DRREDDY", "DIVISLAB", "LUPIN", "AUROPHARMA", "MANKIND", "TORNTPHARM", "ZYDUSLIFE", "ALKEM", "BIOCON", "GLENMARK"
        ]
    },
    {
        "symbol": "^CNXENERGY",
        "code": "NIFTYENERGY",
        "name": "NIFTY ENERGY",
        "type": "SECTOR",
        "description": "Sector index reflecting petroleum, gas, oil refining, and power generation companies.",
        "constituents": [
            "RELIANCE", "NTPC", "ONGC", "POWERGRID", "BPCL", "IOC", "GAIL", "TATAPOWER", "ADANIGREEN", "COALINDIA"
        ]
    },
    {
        "symbol": "^CNX100",
        "code": "NIFTY100",
        "name": "NIFTY 100",
        "type": "BROAD_MARKET",
        "description": "Broad market index measuring the top 100 large-cap Indian equities.",
        "constituents": [
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "TATAMOTORS", "SBIN", "BHARTIARTL", "ITC", "LT",
            "AXISBANK", "KOTAKBANK", "HINDUNILVR", "ASIANPAINT", "MARUTI", "SUNPHARMA", "TITAN", "BAJFINANCE",
            "BAJAJFINSV", "ULTRACEMCO", "NTPC", "ONGC", "POWERGRID", "JSWSTEEL", "TATASTEEL", "COALINDIA",
            "HCLTECH", "WIPRO", "TECHM", "LTIM", "GRASIM", "HEROMOTOCO", "EICHERMOT", "M&M", "BPCL", "IOC",
            "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "DIVISLAB", "DRREDDY", "CIPLA", "TATACONSUM", "BRITANNIA",
            "NESTLEIND", "SBILIFE", "HDFCLIFE", "BAJAJ-AUTO", "INDUSINDBK", "SHRIRAMFIN", "DLF", "HAL", "ZOMATO",
            "TRENT", "BEL", "SIEMENS", "ABB", "VBL", "PIDILITIND", "SRF", "GODREJPROP", "TATACOMM", "INDIAMART"
        ]
    }
]


class IndexUniverseProvider:
    def __init__(self):
        self.provider = YFinanceProvider()

    def list_indices(self, search: Optional[str] = None) -> List[Dict[str, Any]]:
        results = []
        clean_q = search.lower().strip() if search else None

        for idx in INDEX_REGISTRY:
            if clean_q:
                match = (clean_q in idx["symbol"].lower() or 
                         clean_q in idx["name"].lower() or 
                         clean_q in idx["code"].lower() or
                         clean_q in idx["type"].lower())
                if not match:
                    continue

            # Fetch live/cached index quote
            idx_df = self.provider.fetch_sector_data(idx["symbol"], period="5d")
            price = None
            change = 0.0
            change_pct = 0.0
            data_status = "UNAVAILABLE"

            if not idx_df.empty and len(idx_df) >= 1:
                price = float(idx_df["close"].iloc[-1])
                data_status = "LATEST_AVAILABLE"
                if len(idx_df) >= 2:
                    prev_close = float(idx_df["close"].iloc[-2])
                    change = price - prev_close
                    change_pct = (change / prev_close) * 100.0 if prev_close > 0 else 0.0

            results.append({
                "symbol": idx["symbol"],
                "code": idx["code"],
                "name": idx["name"],
                "type": idx["type"],
                "description": idx["description"],
                "constituents_count": len(idx["constituents"]),
                "price": round(price, 2) if price else None,
                "change": round(change, 2),
                "change_pct": round(change_pct, 2),
                "source": "YFINANCE",
                "data_status": data_status
            })

        return results

    def get_index_details(self, index_symbol: str, timeframe: str = "1y") -> Optional[Dict[str, Any]]:
        clean_sym = index_symbol.upper().strip()
        idx_meta = None
        for item in INDEX_REGISTRY:
            if item["symbol"] == clean_sym or item["code"] == clean_sym or item["name"].replace(" ", "").upper() == clean_sym:
                idx_meta = item
                break

        if not idx_meta:
            return None

        tf_lower = timeframe.lower().strip()
        tf_map = {
            "1d": ("1d", "5m"),
            "1w": ("5d", "15m"),
            "1m": ("1mo", "1d"),
            "3m": ("3mo", "1d"),
            "6m": ("6mo", "1d"),
            "1y": ("1y", "1d"),
            "3y": ("3y", "1d"),
            "5y": ("5y", "1d")
        }
        period, interval = tf_map.get(tf_lower, ("1y", "1d"))

        # Fetch index OHLCV & history
        idx_df = self.provider.fetch_sector_data(idx_meta["symbol"], period=period, interval=interval)
        price = None
        prev_close = None
        change = 0.0
        change_pct = 0.0
        history_status = "UNAVAILABLE"
        timestamps = []
        historical_prices = []

        if not idx_df.empty:
            price = float(idx_df["close"].iloc[-1])
            history_status = "AVAILABLE"
            raw_dates = idx_df["date"].values
            is_intraday = interval in ("1m", "5m", "15m", "30m", "60m", "1h")
            timestamps = []
            for d in raw_dates:
                if hasattr(d, "strftime"):
                    timestamps.append(d.strftime("%Y-%m-%d %H:%M") if is_intraday else d.strftime("%Y-%m-%d"))
                else:
                    str_d = str(d)
                    timestamps.append(str_d[:16].replace("T", " ") if is_intraday else str_d[:10])
            historical_prices = [round(float(p), 2) for p in idx_df["close"].values]

            if len(idx_df) >= 2:
                prev_close = float(idx_df["close"].iloc[-2])
                change = price - prev_close
                change_pct = (change / prev_close) * 100.0 if prev_close > 0 else 0.0

        # Calculate constituent quotes & breadth insights
        constituents = idx_meta["constituents"]
        advances = 0
        declines = 0
        unchanged = 0
        available_quotes = 0
        top_gainer = None
        top_loser = None

        valid_quotes = []

        for sym in constituents:
            info = self.provider.get_stock_info(sym)
            p = info.get("last_price")
            ch_pct = info.get("change_pct", 0.0)

            if p and p > 0:
                available_quotes += 1
                valid_quotes.append({"symbol": sym, "company_name": info.get("company_name", sym), "change_pct": ch_pct})
                if ch_pct > 0:
                    advances += 1
                elif ch_pct < 0:
                    declines += 1
                else:
                    unchanged += 1

        if valid_quotes:
            valid_quotes.sort(key=lambda x: x["change_pct"], reverse=True)
            top_gainer = f"{valid_quotes[0]['symbol']} (+{valid_quotes[0]['change_pct']:.2f}%)"
            top_loser = f"{valid_quotes[-1]['symbol']} ({valid_quotes[-1]['change_pct']:.2f}%)"

        return {
            "symbol": idx_meta["symbol"],
            "code": idx_meta["code"],
            "name": idx_meta["name"],
            "type": idx_meta["type"],
            "description": idx_meta["description"],
            "current_level": round(price, 2) if price else None,
            "previous_close": round(prev_close, 2) if prev_close else None,
            "change": round(change, 2),
            "change_pct": round(change_pct, 2),
            "constituents_total": len(constituents),
            "source": "YFINANCE",
            "data_status": "LATEST_AVAILABLE" if price else "UNAVAILABLE",
            "breadth": {
                "available_quotes": available_quotes,
                "total_constituents": len(constituents),
                "advances": advances,
                "declines": declines,
                "unchanged": unchanged,
                "unavailable": len(constituents) - available_quotes,
                "top_gainer": top_gainer or "NONE",
                "top_loser": top_loser or "NONE"
            },
            "history": {
                "status": history_status,
                "timestamps": timestamps,
                "prices": historical_prices
            }
        }

    def get_index_constituents(self, index_symbol: str, search: Optional[str] = None) -> List[Dict[str, Any]]:
        clean_sym = index_symbol.upper().strip()
        idx_meta = None
        for item in INDEX_REGISTRY:
            if item["symbol"] == clean_sym or item["code"] == clean_sym or item["name"].replace(" ", "").upper() == clean_sym:
                idx_meta = item
                break

        if not idx_meta:
            return []

        clean_q = search.lower().strip() if search else None
        results = []

        for sym in idx_meta["constituents"]:
            master = stock_universe.get_stock_by_symbol(sym)
            comp_name = master["company_name"] if master else sym
            sec = master.get("sector") if master else None

            if clean_q:
                match = (clean_q in sym.lower() or clean_q in comp_name.lower())
                if not match:
                    continue

            info = self.provider.get_stock_info(sym)
            p = info.get("last_price")
            has_quote = (p is not None and p > 0)

            results.append({
                "symbol": sym,
                "company_name": comp_name,
                "sector": sec,
                "price": round(p, 2) if has_quote else None,
                "change": round(info.get("change", 0.0), 2) if has_quote else 0.0,
                "change_pct": round(info.get("change_pct", 0.0), 2) if has_quote else 0.0,
                "source": "YFINANCE",
                "data_status": "LATEST_AVAILABLE" if has_quote else "UNAVAILABLE"
            })

        return results


index_universe = IndexUniverseProvider()
