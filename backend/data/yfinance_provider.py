import yfinance as yf
import pandas as pd
import logging
import re
import datetime
import time
from typing import Dict, Any
from backend.data.provider import BaseDataProvider

logger = logging.getLogger(__name__)

TICKER_MAP = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFY": "INFY.NS",
    "INFOSYS": "INFY.NS",
    "HDFCBANK": "HDFCBANK.NS",
    "HDFC": "HDFCBANK.NS",
    "ICICIBANK": "ICICIBANK.NS",
    "TATAMOTORS": "TATAMOTORS.NS",
    "SBIN": "SBIN.NS",
    "SBI": "SBIN.NS",
    "BHARTIARTL": "BHARTIARTL.NS",
    "AIRTEL": "BHARTIARTL.NS",
    "ITC": "ITC.NS",
    "SUNPHARMA": "SUNPHARMA.NS",
    "MARUTI": "MARUTI.NS",
    "KOTAKBANK": "KOTAKBANK.NS",
    "WIPRO": "WIPRO.NS",
    "AXISBANK": "AXISBANK.NS",
    "LT": "LT.NS",
    "L&T": "LT.NS",
    "TITAN": "TITAN.NS",
    "BAJFINANCE": "BAJFINANCE.NS",
    "BAJAJFINANCE": "BAJFINANCE.NS",
    "BAJAJ-AUTO": "BAJAJ-AUTO.NS",
    "BAJAJAUTO": "BAJAJ-AUTO.NS",
    "BAJAJ_AUTO": "BAJAJ-AUTO.NS",
    "M&M": "M&M.NS",
    "MM": "M&M.NS",
    "M_M": "M&M.NS",
    "MAHINDRA": "M&M.NS",
    "DIXON": "DIXON.NS",
    "ZOMATO": "ZOMATO.NS",
    "ASIANPAINT": "ASIANPAINT.NS",
    "ADANIENT": "ADANIENT.NS",
    "HCLTECH": "HCLTECH.NS",
    "NESTLEIND": "NESTLEIND.NS",
    "TATACONSUM": "TATACONSUM.NS",
    "TATASTEEL": "TATASTEEL.NS",
    "NTPC": "NTPC.NS",
    "POWERGRID": "POWERGRID.NS",
    "ONGC": "ONGC.NS",
    "COALINDIA": "COALINDIA.NS",
    "ULTRACEMCO": "ULTRACEMCO.NS",
    "GRASIM": "GRASIM.NS",
    "HEROMOTOCO": "HEROMOTOCO.NS",
    "EICHERMOT": "EICHERMOT.NS",
    "HINDUNILVR": "HINDUNILVR.NS",
    "BRITANNIA": "BRITANNIA.NS",
    "CIPLA": "CIPLA.NS",
    "DRREDDY": "DRREDDY.NS",
    "APOLLOHOSP": "APOLLOHOSP.NS",
    "DIVISLAB": "DIVISLAB.NS",
    "TECHM": "TECHM.NS",
    "LTIM": "LTIM.NS",
    "JSWSTEEL": "JSWSTEEL.NS",
    "HINDALCO": "HINDALCO.NS",
    "TRENT": "TRENT.NS",
    "BEL": "BEL.NS",
    "HAL": "HAL.NS",
    "VBL": "VBL.NS",
    "SHRIRAMFIN": "SHRIRAMFIN.NS",
    "CHOLAFIN": "CHOLAFIN.NS",
    "INDUSINDBK": "INDUSINDBK.NS",
    "BANKBARODA": "BANKBARODA.NS",
    "PNB": "PNB.NS",
    "NIFTY": "^NSEI",
    "NIFTY50": "^NSEI",
    "BANKNIFTY": "^NSEBANK"
}

import os

CACHE_DIR = os.path.join(os.path.dirname(__file__), ".provider_cache")
try:
    os.makedirs(CACHE_DIR, exist_ok=True)
except Exception:
    pass


class YFinanceProvider(BaseDataProvider):
    _df_cache = {}
    _info_cache = {}

    def normalize_symbol(self, symbol: str) -> tuple:
        raw_sym = str(symbol or "").upper().strip()
        if raw_sym in TICKER_MAP:
            return raw_sym, TICKER_MAP[raw_sym]

        sym = re.sub(r'[^A-Z0-9\-\.\^&_]', '', raw_sym)
        if sym.startswith("^"):
            return sym, sym
        if sym.endswith(".NS"):
            clean_sym = sym[:-3]
            yf_symbol = TICKER_MAP.get(clean_sym, sym)
            return clean_sym, yf_symbol
        if sym.endswith(".BO"):
            clean_sym = sym[:-3]
            return clean_sym, sym
        clean_sym = sym
        yf_symbol = TICKER_MAP.get(clean_sym, f"{clean_sym}.NS")
        return clean_sym, yf_symbol

    REQUIRED_OBSERVATIONS = {
        "30d": 20,
        "1mo": 20,
        "5d": 3,
        "1d": 1,
        "3m": 60,
        "3mo": 60,
        "6m": 120,
        "6mo": 120,
        "1y": 200,
        "3y": 600,
        "5y": 1000,
    }

    def normalize_period(self, period: str) -> str:
        p = str(period or "").strip().lower()
        if p == "3m":
            return "3mo"
        if p == "6m":
            return "6mo"
        return p

    def _load_disk_fallback(self, clean_prefix: str, period: str) -> pd.DataFrame:
        period = self.normalize_period(period)
        min_required = self.REQUIRED_OBSERVATIONS.get(period, 1)

        exact_file = os.path.join(CACHE_DIR, f"{clean_prefix}_{period}.json")
        if os.path.exists(exact_file):
            try:
                df = pd.read_json(exact_file, orient="records")
                if not df.empty and "date" in df.columns:
                    df["date"] = pd.to_datetime(df["date"])
                    if len(df) >= min_required:
                        return df
            except Exception:
                pass

        if os.path.exists(CACHE_DIR):
            for fname in os.listdir(CACHE_DIR):
                if fname.startswith(clean_prefix) and fname.endswith(".json"):
                    fpath = os.path.join(CACHE_DIR, fname)
                    try:
                        df = pd.read_json(fpath, orient="records")
                        if not df.empty and "date" in df.columns:
                            df["date"] = pd.to_datetime(df["date"])
                            if len(df) >= min_required:
                                if period in ["30d", "1mo", "5d", "1d"]:
                                    return df.tail(30).copy() if len(df) >= 30 else df.copy()
                                elif period in ["3m", "3mo"]:
                                    return df.tail(65).copy() if len(df) >= 65 else df.copy()
                                elif period in ["6m", "6mo"]:
                                    return df.tail(125).copy() if len(df) >= 125 else df.copy()
                                elif period == "1y":
                                    return df.tail(250).copy() if len(df) >= 250 else df.copy()
                                elif period == "3y":
                                    return df.tail(750).copy() if len(df) >= 750 else df.copy()
                                elif period == "5y":
                                    return df.tail(1250).copy() if len(df) >= 1250 else df.copy()
                                return df.copy()
                    except Exception:
                        pass
        return pd.DataFrame()

    def fetch_stock_data(self, symbol: str, period: str = "3mo") -> pd.DataFrame:
        period = self.normalize_period(period)
        clean_sym, yf_symbol = self.normalize_symbol(symbol)
        cache_key = (clean_sym, period)
        disk_filename = os.path.join(CACHE_DIR, f"stock_{clean_sym}_{period}.json")
        now = time.time()
        min_required = self.REQUIRED_OBSERVATIONS.get(period, 1)
        
        if cache_key in YFinanceProvider._df_cache:
            cached_time, cached_df = YFinanceProvider._df_cache[cache_key]
            if now - cached_time < 86400 and not cached_df.empty and len(cached_df) >= min_required:
                return cached_df.copy()

        df_fallback = self._load_disk_fallback(f"stock_{clean_sym}", period)
        if not df_fallback.empty:
            YFinanceProvider._df_cache[cache_key] = (now, df_fallback)
            return df_fallback.copy()

        logger.info(f"[DATA] Fetching real market OHLCV for {yf_symbol} (period={period})")
        try:
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(period=period)
            if df.empty and not yf_symbol.endswith(".NS") and not yf_symbol.startswith("^"):
                df = yf.Ticker(f"{clean_sym}.NS").history(period=period)
            if df.empty and not yf_symbol.endswith(".BO") and not yf_symbol.startswith("^"):
                df = yf.Ticker(f"{clean_sym}.BO").history(period=period)

            if df.empty:
                if cache_key in YFinanceProvider._df_cache:
                    return YFinanceProvider._df_cache[cache_key][1].copy()
                df_disk = self._load_disk_fallback(f"stock_{clean_sym}", period)
                if not df_disk.empty:
                    YFinanceProvider._df_cache[cache_key] = (now, df_disk)
                    return df_disk.copy()
                logger.warning(f"[DATA] No data returned for symbol {symbol}")
                return pd.DataFrame()

            df.reset_index(inplace=True)
            df.rename(columns={
                "Date": "date",
                "Datetime": "date",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume"
            }, inplace=True)

            try:
                df.to_json(disk_filename, orient="records", date_format="iso")
            except Exception:
                pass

            YFinanceProvider._df_cache[cache_key] = (now, df.copy())
            return df
        except Exception as e:
            logger.error(f"[DATA] Failed to fetch data for {symbol}: {e}")
            if cache_key in YFinanceProvider._df_cache:
                return YFinanceProvider._df_cache[cache_key][1].copy()
            df_disk = self._load_disk_fallback(f"stock_{clean_sym}", period)
            if not df_disk.empty:
                return df_disk.copy()
            return pd.DataFrame()

    def fetch_sector_data(self, sector_symbol: str = "^NSEI", period: str = "1y", interval: str = "1d") -> pd.DataFrame:
        period = self.normalize_period(period)
        clean_sym, yf_symbol = self.normalize_symbol(sector_symbol)
        clean_sec = clean_sym.replace("^", "IDX_")
        cache_key = (clean_sym, period, interval)
        disk_filename = os.path.join(CACHE_DIR, f"sector_{clean_sec}_{period}_{interval}.json")
        now = time.time()
        min_required = self.REQUIRED_OBSERVATIONS.get(period, 1)

        if cache_key in YFinanceProvider._df_cache:
            cached_time, cached_df = YFinanceProvider._df_cache[cache_key]
            if now - cached_time < 86400 and not cached_df.empty and len(cached_df) >= min_required:
                return cached_df.copy()

        df_fallback = self._load_disk_fallback(f"sector_{clean_sec}", period)
        if not df_fallback.empty:
            YFinanceProvider._df_cache[cache_key] = (now, df_fallback)
            return df_fallback.copy()

        logger.info(f"[DATA] Fetching sector benchmark data for {yf_symbol} (period={period}, interval={interval})")
        try:
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(period=period, interval=interval)
            if df.empty:
                if cache_key in YFinanceProvider._df_cache:
                    return YFinanceProvider._df_cache[cache_key][1].copy()
                df_disk = self._load_disk_fallback(f"sector_{clean_sec}", period)
                if not df_disk.empty:
                    YFinanceProvider._df_cache[cache_key] = (now, df_disk)
                    return df_disk.copy()
                logger.warning(f"[DATA] No data returned for sector symbol {sector_symbol}")
                return pd.DataFrame()

            df.reset_index(inplace=True)
            df.rename(columns={
                "Date": "date",
                "Datetime": "date",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume"
            }, inplace=True)

            try:
                df.to_json(disk_filename, orient="records", date_format="iso")
            except Exception:
                pass

            YFinanceProvider._df_cache[cache_key] = (now, df.copy())
            return df
        except Exception as e:
            logger.error(f"[DATA] Failed to fetch sector data for {sector_symbol}: {e}")
            if cache_key in YFinanceProvider._df_cache:
                return YFinanceProvider._df_cache[cache_key][1].copy()
            df_disk = self._load_disk_fallback(f"sector_{clean_sec}", period)
            if not df_disk.empty:
                return df_disk.copy()
            return pd.DataFrame()

    def get_stock_info(self, symbol: str) -> Dict[str, Any]:
        clean_sym, yf_symbol = self.normalize_symbol(symbol)
        now_time = time.time()
        if clean_sym in YFinanceProvider._info_cache:
            cached_time, cached_info = YFinanceProvider._info_cache[clean_sym]
            if now_time - cached_time < 300 and cached_info.get("data_status") == "LATEST_AVAILABLE":
                return cached_info.copy()

        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            ticker = yf.Ticker(yf_symbol)
            info = ticker.fast_info
            last_price = getattr(info, "last_price", None)
            prev_close = getattr(info, "previous_close", None)
            
            if last_price and prev_close and prev_close > 0:
                change = round(last_price - prev_close, 2)
                change_pct = round(((last_price - prev_close) / prev_close) * 100.0, 2)
            else:
                change = 0.0
                change_pct = 0.0

            # Fallback to recent history if fast_info last_price is missing or None
            if not last_price or last_price == 0.0:
                hist_df = self.fetch_stock_data(clean_sym, period="5d")
                if not hist_df.empty and "close" in hist_df.columns:
                    last_price = float(hist_df["close"].iloc[-1])
                    if len(hist_df) >= 2:
                        prev_close = float(hist_df["close"].iloc[-2])
                        change = round(last_price - prev_close, 2)
                        change_pct = round(((last_price - prev_close) / prev_close) * 100.0, 2) if prev_close > 0 else 0.0

            res_dict = {
                "symbol": clean_sym,
                "last_price": round(float(last_price), 2) if last_price else 0.0,
                "previous_close": round(float(prev_close), 2) if prev_close else 0.0,
                "change": change,
                "change_pct": change_pct,
                "open": round(float(getattr(info, "open", 0.0)), 2) if getattr(info, "open", None) else 0.0,
                "day_high": round(float(getattr(info, "day_high", 0.0)), 2) if getattr(info, "day_high", None) else 0.0,
                "day_low": round(float(getattr(info, "day_low", 0.0)), 2) if getattr(info, "day_low", None) else 0.0,
                "volume": int(getattr(info, "last_volume", 0)) if getattr(info, "last_volume", None) else 0,
                "currency": getattr(info, "currency", "INR"),
                "source": "YFINANCE",
                "data_status": "LATEST_AVAILABLE" if last_price and last_price > 0 else "UNAVAILABLE",
                "fetch_timestamp": now_str
            }
            try:
                full_info = ticker.info
                if isinstance(full_info, dict):
                    for k, v in full_info.items():
                        if k not in res_dict:
                            res_dict[k] = v
            except Exception as ex:
                logger.debug(f"[DATA] Non-critical ticker.info fetch error for {symbol}: {ex}")

            if res_dict["data_status"] == "LATEST_AVAILABLE":
                YFinanceProvider._info_cache[clean_sym] = (now_time, res_dict.copy())

            return res_dict
        except Exception as e:
            logger.warning(f"[DATA] Failed to fetch fast_info for {symbol}: {e}")
            if clean_sym in YFinanceProvider._info_cache:
                cached_info = YFinanceProvider._info_cache[clean_sym][1]
                if cached_info.get("data_status") == "LATEST_AVAILABLE":
                    return cached_info.copy()
            hist_df = self.fetch_stock_data(clean_sym, period="5d")
            if not hist_df.empty and "close" in hist_df.columns:
                last_price = float(hist_df["close"].iloc[-1])
                prev_close = float(hist_df["close"].iloc[-2]) if len(hist_df) >= 2 else last_price
                change = round(last_price - prev_close, 2)
                change_pct = round(((last_price - prev_close) / prev_close) * 100.0, 2) if prev_close > 0 else 0.0
                res_fallback = {
                    "symbol": clean_sym,
                    "last_price": round(last_price, 2),
                    "previous_close": round(prev_close, 2),
                    "change": change,
                    "change_pct": change_pct,
                    "source": "YFINANCE",
                    "data_status": "LATEST_AVAILABLE",
                    "fetch_timestamp": now_str
                }
                YFinanceProvider._info_cache[clean_sym] = (now_time, res_fallback.copy())
                return res_fallback
            return {
                "symbol": clean_sym,
                "last_price": 0.0,
                "previous_close": 0.0,
                "change": 0.0,
                "change_pct": 0.0,
                "source": "YFINANCE",
                "data_status": "UNAVAILABLE",
                "fetch_timestamp": now_str
            }
