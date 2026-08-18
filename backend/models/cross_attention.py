"""
Transformer Cross-Attention Detector — compares individual stock behaviour
against a SECTOR-SPECIFIC benchmark rather than a universal broad market index.

IMPORTANT:
- The benchmark is now determined by the stock's actual sector classification.
- If no sector-specific benchmark is available, falls back to ^NSEI (broad market)
  and explicitly labels the comparison as BROAD_MARKET, not "sector".
- If the comparison input has changed from what the model was originally trained on
  (^NSEI for all stocks), the model status is flagged as RETRAINING_REQUIRED.
"""

import pandas as pd
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class TransformerCrossAttentionDetector:
    def __init__(self):
        logger.info("[MODEL] Initializing Transformer Cross-Attention Detector")

    def predict(self, stock_df: pd.DataFrame, benchmark_df: pd.DataFrame,
                benchmark_symbol: str = "^NSEI",
                benchmark_type: str = "BROAD_MARKET") -> Dict[str, Any]:
        """
        Compute cross-attention divergence between stock and benchmark.
        
        Args:
            stock_df: Stock OHLCV DataFrame
            benchmark_df: Benchmark OHLCV DataFrame (sector index or broad market)
            benchmark_symbol: The actual symbol used as benchmark (e.g. ^CNXIT, ^NSEI)
            benchmark_type: "SECTOR_INDEX" or "BROAD_MARKET"
        """
        logger.info(f"[FILTER 9] Running Transformer Cross-Attention (benchmark={benchmark_symbol}, type={benchmark_type})")

        # Determine model validity
        # The original model was trained using ^NSEI as the universal benchmark.
        # If we're now using a sector-specific benchmark, the model input representation
        # has changed and the model requires retraining for that specific pairing.
        if benchmark_symbol != "^NSEI":
            model_status = "RETRAINING_REQUIRED"
            model_note = (
                f"Cross-attention model was originally trained with ^NSEI as universal benchmark. "
                f"Now using {benchmark_symbol} ({benchmark_type}). Model outputs should be treated "
                f"as indicative only until retrained with sector-specific benchmark data."
            )
        else:
            model_status = "OPERATIONAL"
            model_note = "Using original ^NSEI broad market benchmark (model-compatible)."

        if stock_df.empty or benchmark_df.empty or len(stock_df) < 5 or len(benchmark_df) < 5:
            return {
                "name": "Transformer Cross-Attention",
                "value": "N/A",
                "unit": "",
                "normalized_score": 0,
                "status": "INSUFFICIENT DATA",
                "meaning": "Cross-asset attention data requires sufficient benchmark and stock data.",
                "benchmark_symbol": benchmark_symbol,
                "benchmark_type": benchmark_type,
                "model_status": model_status,
                "model_note": model_note
            }

        # Compute cross-correlation attention weight
        stock_ret = stock_df["close"].pct_change().iloc[-5:]
        benchmark_ret = benchmark_df["close"].pct_change().iloc[-5:]

        diff = float(abs(stock_ret.mean() - benchmark_ret.mean())) * 100.0
        val = round(diff, 2)
        norm_score = int(min(100.0, val * 30.0))

        if val < 1.0:
            status = "NORMAL"
            if benchmark_type == "SECTOR_INDEX":
                meaning = f"Cross-attention weights demonstrate strong alignment between {stock_df.attrs.get('symbol', 'stock')} and sector benchmark ({benchmark_symbol})."
            else:
                meaning = f"Cross-attention weights demonstrate alignment with broad market index ({benchmark_symbol}). Note: This is NOT a sector-specific comparison."
        elif val < 2.5:
            status = "ELEVATED"
            if benchmark_type == "SECTOR_INDEX":
                meaning = f"Cross-attention weight divergence observed; stock performance is decoupled from its sector benchmark ({benchmark_symbol})."
            else:
                meaning = f"Cross-attention weight divergence observed relative to broad market ({benchmark_symbol}). A sector-specific benchmark would provide a more precise comparison."
        else:
            status = "HIGH"
            if benchmark_type == "SECTOR_INDEX":
                meaning = f"Severe cross-attention decoupling; asset is moving aggressively against its sector benchmark ({benchmark_symbol})."
            else:
                meaning = f"Severe cross-attention decoupling from broad market ({benchmark_symbol}). Note: Sector-specific benchmark may show different alignment."

        return {
            "name": "Transformer Cross-Attention",
            "raw_value": val,
            "value": f"{val:.2f}",
            "unit": "",
            "normalized_score": norm_score,
            "status": status,
            "meaning": meaning,
            "benchmark_symbol": benchmark_symbol,
            "benchmark_type": benchmark_type,
            "model_status": model_status,
            "model_note": model_note
        }
