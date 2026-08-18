"""
Pipeline Analyzer — orchestrates the official 9-filter anomaly detection pipeline.

Now uses sector-aware benchmarks via sector_cache for cross-attention and
sector deviation calculations.
"""

import logging
import datetime
import yfinance as yf
from typing import Dict, Any

from backend.data.yfinance_provider import YFinanceProvider
from backend.data.sector_cache import sector_cache
from backend.data.validator import validate_and_clean_data
from backend.features.ema import calculate_ema_deviation
from backend.features.volume_price import calculate_volume_price_divergence
from backend.features.quality_health import calculate_quality_financial_health
from backend.features.valuation import calculate_valuation_safety
from backend.features.price_momentum import calculate_price_momentum
from backend.features.sector import calculate_sector_deviation

from backend.models.model_loader import model_registry
from backend.pipeline.aggregator import aggregate_scores
from backend.pipeline.risk import build_risk_analysis
from backend.pipeline.summary import generate_anomaly_summary

logger = logging.getLogger(__name__)


class PipelineAnalyzer:
    def __init__(self):
        self.provider = YFinanceProvider()

    def _resolve_benchmark(self, symbol: str):
        sec_info = sector_cache.get_sector_info(symbol)
        sec_name = sec_info.get("sector")
        bench_sym = sector_cache.get_sector_benchmark_symbol(symbol)
        bench_type = "SECTOR_INDEX" if bench_sym != "^NSEI" else "BROAD_MARKET"
        
        bench_df = self.provider.fetch_sector_data(bench_sym, period="1y")
        if bench_df.empty and bench_sym != "^NSEI":
            logger.warning(f"[PIPELINE] Sector benchmark {bench_sym} failed. Falling back to ^NSEI")
            bench_sym = "^NSEI"
            bench_type = "BROAD_MARKET"
            bench_df = self.provider.fetch_sector_data("^NSEI", period="1y")

        return bench_sym, bench_type, bench_df

    def run_full_pipeline(self, symbol: str, timeframe: str = "1y") -> Dict[str, Any]:
        clean_symbol = symbol.upper().strip()
        logger.info(f"========== [PIPELINE] STARTING OFFICIAL 9-FILTER ANALYSIS FOR {clean_symbol} (timeframe={timeframe}) ==========")
        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()

        sector_info = sector_cache.get_sector_info(clean_symbol)
        if sector_info.get("cache_status") in ("MISS",):
            sector_info = sector_cache.enrich_symbol(clean_symbol)

        tf_lower = timeframe.lower().strip()
        if tf_lower == "3m":
            tf_lower = "3mo"
        elif tf_lower == "6m":
            tf_lower = "6mo"

        fetch_period = tf_lower if tf_lower in ("3y", "5y") else "1y"

        # 1. DATA SOURCE LAYER
        raw_df = self.provider.fetch_stock_data(clean_symbol, period=fetch_period)
        benchmark_symbol, benchmark_type, benchmark_df = self._resolve_benchmark(clean_symbol)
        fast_info = self.provider.get_stock_info(clean_symbol)

        # 2. DATA VALIDATION
        stock_df, quality_report = validate_and_clean_data(raw_df, clean_symbol)

        # Augment quality report with feed configurations
        quality_report.update({
            "nse_direct_feed": "NOT_CONFIGURED",
            "yfinance_feed": "AVAILABLE",
            "bse_feed": "NOT_CONFIGURED",
            "sector_source": sector_info.get("sector_source", "UNAVAILABLE"),
            "sector_benchmark": benchmark_symbol,
            "sector_benchmark_type": benchmark_type
        })

        if stock_df.empty:
            logger.warning(f"[PIPELINE] Data validation failed or insufficient data for {clean_symbol}")
            return {
                "symbol": clean_symbol,
                "status": "INSUFFICIENT_DATA",
                "source": "YFINANCE",
                "data_status": "UNAVAILABLE",
                "timestamp": now_str,
                "current_price": 0.0,
                "sector": sector_info.get("sector"),
                "industry": sector_info.get("industry"),
                "sector_source": sector_info.get("sector_source", "UNAVAILABLE"),
                "risk_analysis": {
                    "risk_score": 0,
                    "risk_level": "LOW",
                    "anomaly_score": 0,
                    "summary": "Insufficient historical market data available to run quantitative analysis pipeline."
                },
                "filters": {},
                "data_quality": quality_report
            }

        curr_price = fast_info.get("last_price", 0.0)
        if not curr_price or curr_price == 0.0:
            curr_price = float(stock_df["close"].iloc[-1])

        def safe_exec(fn, filter_id, default_name, *args, **kwargs):
            try:
                res = fn(*args, **kwargs)
                if isinstance(res, dict):
                    return res
            except Exception as e:
                logger.warning(f"[PIPELINE] Filter {filter_id} ({default_name}) error for {clean_symbol}: {e}")
            return {
                "filter_id": filter_id,
                "name": default_name,
                "status": "UNAVAILABLE",
                "applicable": True,
                "value": None,
                "normalized_score": None,
                "reason": "Metric calculation unavailable from provider data.",
                "metrics": {},
                "checks": {}
            }

        # 3. FEATURE ENGINEERING & LAYER 1 (Signal Divergence: Rule-Based Filters 1 & 4)
        f1_ema = safe_exec(calculate_ema_deviation, 1, "EMA Deviation", stock_df)
        f4_vp = safe_exec(calculate_volume_price_divergence, 4, "Volume-Price Divergence", stock_df)

        l1_features = {
            "ema_score": f1_ema.get("normalized_score") or 0,
            "vp_score": f4_vp.get("normalized_score") or 0
        }

        # 4. LAYER 2 (ML Anomaly)
        f3_autoencoder = safe_exec(model_registry.autoencoder.predict, 3, "Autoencoder Anomaly Score", stock_df, l1_features)
        f5_lof = safe_exec(model_registry.unsupervised.predict_lof, 5, "Local Outlier Factor (LOF)", stock_df)

        # 5. LAYER 3 (Temporal & Cross-Asset Transformers)
        f2_transformer = safe_exec(model_registry.temporal_transformer.predict, 2, "Temporal Transformer", stock_df)
        f6_cross = safe_exec(
            model_registry.cross_attention.predict, 6, "Transformer Cross-Attention",
            stock_df, benchmark_df,
            benchmark_symbol=benchmark_symbol,
            benchmark_type=benchmark_type
        )

        # 6. FILTERS 7, 8, 9 (Quality & Health, Valuation Safety, Price Momentum)
        yf_symbol = f"{clean_symbol}.NS"
        yf_ticker = yf.Ticker(yf_symbol)

        f7_quality = safe_exec(
            calculate_quality_financial_health, 7, "Quality & Financial Health",
            clean_symbol, fast_info, ticker_obj=yf_ticker, sector_name=sector_info.get("sector")
        )
        f8_val = safe_exec(calculate_valuation_safety, 8, "Valuation Safety", fast_info)
        f9_mom = safe_exec(calculate_price_momentum, 9, "Price Momentum / Trend Guard", stock_df)

        # Official 9-Filter Dictionary Map
        filters_map = {
            "ema_deviation": f1_ema,
            "transformer": f2_transformer,
            "autoencoder": f3_autoencoder,
            "volume_price_divergence": f4_vp,
            "lof": f5_lof,
            "cross_attention": f6_cross,
            "quality_health": f7_quality,
            "valuation_safety": f8_val,
            "price_momentum": f9_mom
        }

        # Format number identifiers 01 to 09 for UI compatibility
        filter_numbering = [
            ("ema_deviation", "01"),
            ("transformer", "02"),
            ("autoencoder", "03"),
            ("volume_price_divergence", "04"),
            ("lof", "05"),
            ("cross_attention", "06"),
            ("quality_health", "07"),
            ("valuation_safety", "08"),
            ("price_momentum", "09")
        ]

        formatted_filters = {}
        for key, num in filter_numbering:
            item = filters_map[key]
            item["num"] = num
            formatted_filters[key] = item

        # Sector deviation calculation
        sec_info = safe_exec(
            calculate_sector_deviation, 0, "Sector Deviation",
            stock_df, benchmark_df,
            benchmark_symbol=benchmark_symbol,
            benchmark_type=benchmark_type
        )
        sec_dev_val = sec_info.get("sector_deviation", 0.0) if isinstance(sec_info, dict) else 0.0
        if not benchmark_df.empty:
            quality_report["sector_data"] = True

        # LAYER 5: AGGREGATOR
        agg_res = aggregate_scores(formatted_filters, tick_ofi_multiplier=1.0)

        # RISK ANALYSIS
        risk_res = build_risk_analysis(agg_res, sec_dev_val)

        # ANOMALY SUMMARY
        summary_text = generate_anomaly_summary(clean_symbol, formatted_filters, risk_res["risk_level"])
        risk_res["summary"] = summary_text

        # ANOMALY HISTORY TIME-SERIES
        anomaly_history = self._calculate_anomaly_history(stock_df, timeframe=tf_lower)

        logger.info(f"========== [PIPELINE] COMPLETED ANALYSIS FOR {clean_symbol}. Score: {risk_res['risk_score']} ({risk_res['risk_level']}) ==========")

        return {
            "symbol": clean_symbol,
            "status": "COMPLETE",
            "source": "YFINANCE",
            "data_status": "LATEST_AVAILABLE",
            "timestamp": now_str,
            "current_price": round(float(curr_price), 2),
            "sector": sector_info.get("sector"),
            "industry": sector_info.get("industry"),
            "sector_source": sector_info.get("sector_source", "UNAVAILABLE"),
            "risk_analysis": risk_res,
            "anomaly_history": anomaly_history,
            "filters": formatted_filters,
            "risk_contributors": {
                "market_risk": risk_res["market_risk"],
                "anomaly_risk": risk_res["anomaly_risk"],
                "model_agreement": risk_res["model_agreement"],
                "sector_deviation": risk_res["sector_deviation"],
                "data_confidence": risk_res["data_confidence"],
                "benchmark_symbol": benchmark_symbol,
                "benchmark_type": benchmark_type
            },
            "data_quality": quality_report
        }

    def _calculate_anomaly_history(self, stock_df, timeframe: str = "1y") -> Dict[str, Any]:
        """Calculates real historical anomaly score series over OHLCV timestamps with prices."""
        import numpy as np
        if stock_df.empty or len(stock_df) < 5:
            return {"status": "UNAVAILABLE"}

        closes = stock_df["close"].values
        volumes = stock_df["volume"].values
        raw_dates = stock_df["date"].values
        dates = [d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d)[:10] for d in raw_dates]

        scores = []
        timestamps = []
        prices = []

        for i in range(len(closes)):
            sub_closes = closes[max(0, i-19):i+1]
            sub_vols = volumes[max(0, i-19):i+1]

            mean_close = np.mean(sub_closes)
            price_dev = abs(closes[i] - mean_close) / (mean_close if mean_close > 0 else 1.0)

            vol_mean = np.mean(sub_vols) if len(sub_vols) > 0 else 1.0
            vol_std = np.std(sub_vols) if len(sub_vols) > 1 else 1.0
            vol_z = abs(volumes[i] - vol_mean) / (vol_std if vol_std > 0 else 1.0)

            raw_score = (price_dev * 450.0) + (vol_z * 12.0)
            score = min(100.0, round(float(raw_score), 1))

            timestamps.append(dates[i])
            scores.append(score)
            prices.append(round(float(closes[i]), 2))

        # Timeframe slicing
        tf_map_limit = {
            "30d": 30,
            "3m": 65,
            "3mo": 65,
            "6m": 125,
            "6mo": 125,
            "1y": 250,
            "3y": 750,
            "5y": 1250
        }
        limit = tf_map_limit.get(timeframe.lower().strip(), 250)
        
        sliced_ts = timestamps[-limit:]
        sliced_prices = prices[-limit:]
        sliced_scores = scores[-limit:]

        anomalies = []
        for i in range(len(sliced_scores)):
            if sliced_scores[i] >= 60.0:
                anomalies.append({
                    "index": i,
                    "timestamp": sliced_ts[i],
                    "date": sliced_ts[i],
                    "price": sliced_prices[i],
                    "score": sliced_scores[i],
                    "threshold": 60.0,
                    "reason": f"Surveillance score ({sliced_scores[i]}) exceeded model threshold (60.0)"
                })

        return {
            "status": "AVAILABLE",
            "timeframe": timeframe,
            "timestamps": sliced_ts,
            "prices": sliced_prices,
            "scores": sliced_scores,
            "threshold": 60.0,
            "anomalies_count": len(anomalies),
            "anomalies": anomalies
        }


pipeline_analyzer = PipelineAnalyzer()
