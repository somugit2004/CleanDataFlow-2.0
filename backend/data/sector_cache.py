"""
Sector Metadata Cache — yfinance-based sector/industry enrichment layer.

This module provides cached sector/industry classification for NSE equities
using yfinance ticker.info metadata (Yahoo Finance / Morningstar classification).

IMPORTANT:
- Sector data is sourced from Yahoo Finance / Morningstar — a LEGITIMATE THIRD-PARTY
  classification standard. It is NOT official NSE sector data.
- Every classification carries sector_source = "YFINANCE" to indicate provenance.
- Missing/unavailable classifications are returned as null, never fabricated.
- Cache is persisted to disk with configurable TTL (default: 7 days).
"""

import os
import json
import time
import logging
import datetime
import yfinance as yf
from typing import Dict, Any, Optional, List
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

CACHE_FILE = os.path.join(os.path.dirname(__file__), "sector_metadata_cache.json")
CACHE_TTL_DAYS = 7  # Sector classifications rarely change; refresh weekly

# NIFTY sector index mapping for sector-aware pipeline benchmarks
# These are legitimate NSE sector indices available through yfinance
SECTOR_INDEX_MAP = {
    "technology": "^CNXIT",           # NIFTY IT
    "financial-services": "^CNXFIN",  # NIFTY Financial Services (may not be available)
    "energy": "^CNXENERGY",           # NIFTY Energy (may not be available)
    "healthcare": "^CNXPHARMA",       # NIFTY Pharma
    "consumer-defensive": "^CNXFMCG", # NIFTY FMCG (may not be available)
    "consumer-cyclical": "^CNXAUTO",  # NIFTY Auto (may not be available)
    "basic-materials": "^CNXMETAL",   # NIFTY Metal
    "industrials": "^CNXINFRA",       # NIFTY Infrastructure (may not be available)
    "communication-services": "^NSEI", # No dedicated NIFTY Telecom; fallback to broad
    "utilities": "^NSEI",             # No dedicated NIFTY Utilities; fallback to broad
    "real-estate": "^CNXREALTY",      # NIFTY Realty (may not be available)
}


class SectorMetadataCache:
    """
    Persistent, TTL-based cache for yfinance sector/industry metadata.
    
    Architecture:
      NSE EQUITY_L.csv → stock universe
           ↓
      SectorMetadataCache.enrich_symbol(symbol)
           ↓
      yfinance ticker.info (rate-limited, cached)
           ↓
      sector_metadata_cache.json (disk-persisted)
    """

    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._metadata: Dict[str, Any] = {}
        self._load_from_disk()

    def _load_from_disk(self):
        """Load persisted cache from disk if available."""
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._cache = data.get("entries", {})
                    self._metadata = data.get("metadata", {})
                    logger.info(f"[SECTOR CACHE] Loaded {len(self._cache)} cached sector entries from disk.")
            except Exception as e:
                logger.warning(f"[SECTOR CACHE] Failed to load cache from disk: {e}")
                self._cache = {}
                self._metadata = {}

    def _save_to_disk(self):
        """Persist cache to disk."""
        tz_kolkata = ZoneInfo("Asia/Kolkata")
        now_ist = datetime.datetime.now(tz_kolkata).isoformat()
        payload = {
            "metadata": {
                "last_saved_at": now_ist,
                "total_entries": len(self._cache),
                "classified_count": sum(1 for v in self._cache.values() if v.get("sector")),
                "unclassified_count": sum(1 for v in self._cache.values() if not v.get("sector")),
                "cache_ttl_days": CACHE_TTL_DAYS,
                "source": "YFINANCE (Yahoo Finance / Morningstar classification)"
            },
            "entries": self._cache
        }
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            logger.error(f"[SECTOR CACHE] Failed to save cache to disk: {e}")

    def _is_entry_stale(self, entry: Dict[str, Any]) -> bool:
        """Check if a cache entry has exceeded its TTL."""
        cached_at = entry.get("cached_at", 0)
        age_seconds = time.time() - cached_at
        return age_seconds > (CACHE_TTL_DAYS * 86400)

    def get_sector_info(self, symbol: str) -> Dict[str, Any]:
        """
        Get cached sector/industry info for a symbol.
        Returns cached data if fresh, otherwise returns stale data with a flag.
        Does NOT trigger a yfinance fetch — use enrich_symbol() for that.
        """
        clean_sym = symbol.upper().strip()
        entry = self._cache.get(clean_sym)

        if entry and not self._is_entry_stale(entry):
            return entry

        if entry:
            # Stale but available — return with stale flag
            result = dict(entry)
            result["cache_status"] = "STALE"
            return result

        # No cache entry at all
        return {
            "symbol": clean_sym,
            "sector": None,
            "industry": None,
            "sector_key": None,
            "industry_key": None,
            "sector_source": "UNAVAILABLE",
            "cache_status": "MISS"
        }

    def enrich_symbol(self, symbol: str) -> Dict[str, Any]:
        """
        Fetch sector/industry metadata from yfinance for a single symbol.
        Caches the result. Rate-limited by caller.
        """
        clean_sym = symbol.upper().strip()

        # Check fresh cache first
        existing = self._cache.get(clean_sym)
        if existing and not self._is_entry_stale(existing):
            return existing

        yf_symbol = f"{clean_sym}.NS"
        logger.info(f"[SECTOR CACHE] Fetching sector metadata for {yf_symbol} from yfinance")

        try:
            ticker = yf.Ticker(yf_symbol)
            info = ticker.info

            sector = info.get("sector")
            industry = info.get("industry")
            sector_key = info.get("sectorKey")
            industry_key = info.get("industryKey")

            entry = {
                "symbol": clean_sym,
                "sector": sector if sector else None,
                "industry": industry if industry else None,
                "sector_key": sector_key if sector_key else None,
                "industry_key": industry_key if industry_key else None,
                "sector_source": "YFINANCE" if sector else "UNAVAILABLE",
                "cached_at": time.time(),
                "cache_status": "FRESH"
            }

        except Exception as e:
            logger.warning(f"[SECTOR CACHE] Failed to fetch sector for {clean_sym}: {e}")
            entry = {
                "symbol": clean_sym,
                "sector": None,
                "industry": None,
                "sector_key": None,
                "industry_key": None,
                "sector_source": "UNAVAILABLE",
                "cached_at": time.time(),
                "cache_status": "ERROR"
            }

        self._cache[clean_sym] = entry
        self._save_to_disk()
        return entry

    def enrich_batch(self, symbols: List[str], delay: float = 0.4, save_interval: int = 50) -> Dict[str, int]:
        """
        Enrich sector metadata for a batch of symbols with rate limiting.
        Saves to disk periodically during batch processing.
        
        Returns stats dict with counts.
        """
        total = len(symbols)
        enriched = 0
        skipped = 0
        errors = 0

        logger.info(f"[SECTOR CACHE] Starting batch enrichment for {total} symbols (delay={delay}s)")

        for i, sym in enumerate(symbols):
            clean_sym = sym.upper().strip()

            # Skip if fresh cache exists
            existing = self._cache.get(clean_sym)
            if existing and not self._is_entry_stale(existing):
                skipped += 1
                continue

            result = self.enrich_symbol(clean_sym)
            if result.get("sector_source") == "YFINANCE":
                enriched += 1
            else:
                errors += 1

            # Rate limiting
            time.sleep(delay)

            # Periodic disk save
            if (i + 1) % save_interval == 0:
                self._save_to_disk()
                logger.info(f"[SECTOR CACHE] Progress: {i+1}/{total} (enriched={enriched}, skipped={skipped}, errors={errors})")

        self._save_to_disk()
        stats = {
            "total_requested": total,
            "enriched": enriched,
            "skipped_cached": skipped,
            "errors": errors
        }
        logger.info(f"[SECTOR CACHE] Batch enrichment complete: {stats}")
        return stats

    def get_all_sectors(self) -> List[str]:
        """Return sorted list of unique sectors from cached data. Excludes null/None."""
        sectors = set()
        for entry in self._cache.values():
            s = entry.get("sector")
            if s:
                sectors.add(s)
        return sorted(list(sectors))

    def get_cache_stats(self) -> Dict[str, Any]:
        """Return cache statistics."""
        total = len(self._cache)
        classified = sum(1 for v in self._cache.values() if v.get("sector"))
        stale = sum(1 for v in self._cache.values() if self._is_entry_stale(v))
        return {
            "total_entries": total,
            "classified": classified,
            "unclassified": total - classified,
            "stale": stale,
            "fresh": total - stale,
            "coverage_pct": round((classified / total * 100), 1) if total > 0 else 0.0,
            "cache_ttl_days": CACHE_TTL_DAYS
        }

    def get_sector_benchmark_symbol(self, symbol: str) -> str:
        """
        Returns the appropriate sector benchmark index symbol for a given stock.
        Uses the stock's sectorKey to map to a NIFTY sector index.
        Falls back to ^NSEI (broad market) if no sector-specific index is available.
        """
        entry = self._cache.get(symbol.upper().strip(), {})
        sector_key = entry.get("sector_key")

        if sector_key and sector_key in SECTOR_INDEX_MAP:
            return SECTOR_INDEX_MAP[sector_key]

        return "^NSEI"  # Broad market fallback


# Module-level singleton
sector_cache = SectorMetadataCache()
