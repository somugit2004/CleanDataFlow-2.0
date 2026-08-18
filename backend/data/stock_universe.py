"""
Official NSE Stock Universe — loads the NSE equity master and enriches
with yfinance-sourced sector/industry metadata from sector_cache.py.
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from backend.data.nse_master_fetcher import fetch_and_parse_nse_equity_master, LOCAL_JSON_CACHE
from backend.data.sector_cache import sector_cache

logger = logging.getLogger(__name__)


class OfficialNSEStockUniverse:
    def __init__(self):
        self._securities: List[Dict[str, Any]] = []
        self._metadata: Dict[str, Any] = {}
        self.load_universe()

    def load_universe(self, force_refresh: bool = False):
        """Load stock universe from NSE master. Sector data comes from sector_cache."""
        if not force_refresh and os.path.exists(LOCAL_JSON_CACHE):
            try:
                with open(LOCAL_JSON_CACHE, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    self._metadata = cached.get("metadata", {})
                    self._securities = cached.get("securities", [])
                    if len(self._securities) > 500:
                        logger.info(f"[STOCK UNIVERSE] Loaded {len(self._securities)} active NSE securities from local master cache.")
                        return
            except Exception as e:
                logger.warning(f"[STOCK UNIVERSE] Error reading local JSON cache ({e}). Re-fetching...")

        try:
            self._securities, self._metadata = fetch_and_parse_nse_equity_master()
            logger.info(f"[STOCK UNIVERSE] Successfully loaded {len(self._securities)} active equities from official NSE Master.")
        except Exception as e:
            logger.error(f"[STOCK UNIVERSE] Failed to load official NSE master: {e}")

    def _enrich_with_sector(self, stock: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich a stock record with sector metadata from the cache."""
        sector_info = sector_cache.get_sector_info(stock["symbol"])
        result = dict(stock)
        result["sector"] = sector_info.get("sector")         # null if unavailable
        result["industry"] = sector_info.get("industry")     # null if unavailable
        result["sector_source"] = sector_info.get("sector_source", "UNAVAILABLE")
        result["sector_key"] = sector_info.get("sector_key")
        return result

    def get_metadata(self) -> Dict[str, Any]:
        return self._metadata

    def get_all_stocks(self, sector: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all stocks, optionally filtered by sector or search query.
        Enriches each result with cached sector metadata."""
        results = self._securities

        if search:
            clean_q = search.lower().strip()
            results = [s for s in results if clean_q in s["symbol"].lower() or clean_q in s["company_name"].lower()]

        # Enrich with sector data
        enriched = [self._enrich_with_sector(s) for s in results]

        if sector and sector.upper() not in ("ALL", "UNCLASSIFIED"):
            clean_sec = sector.strip()
            enriched = [s for s in enriched if s.get("sector") and s["sector"].lower() == clean_sec.lower()]
        elif sector and sector.upper() == "UNCLASSIFIED":
            enriched = [s for s in enriched if not s.get("sector")]

        return enriched

    def get_stock_by_symbol(self, symbol: str) -> Optional[Dict[str, Any]]:
        clean_sym = symbol.upper().strip()
        for s in self._securities:
            if s["symbol"] == clean_sym:
                return self._enrich_with_sector(s)
        return None

    def get_all_sectors(self) -> List[str]:
        """Return dynamically derived sectors from the sector cache."""
        return sector_cache.get_all_sectors()

    def count(self) -> int:
        return len(self._securities)


stock_universe = OfficialNSEStockUniverse()
