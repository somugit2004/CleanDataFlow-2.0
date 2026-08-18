import re
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, validator
from typing import Dict, Any
from backend.pipeline.analyzer import pipeline_analyzer
from backend.storage.database import save_analysis_log

router = APIRouter()

TIMEFRAME_MAP = {
    "30d": "30d",
    "1m": "30d",
    "1mo": "30d",
    "3m": "3mo",
    "3mo": "3mo",
    "6m": "6mo",
    "6mo": "6mo",
    "1y": "1y",
    "3y": "3y",
    "5y": "5y"
}
VALID_TIMEFRAMES = set(TIMEFRAME_MAP.keys())
SYMBOL_REGEX = re.compile(r"^[A-Za-z0-9\-\.]{1,30}$")

class AnalyzeRequest(BaseModel):
    symbol: str

    @validator("symbol")
    def validate_symbol(cls, v):
        if not v or not SYMBOL_REGEX.match(v.strip()):
            raise ValueError("Symbol must be 1-30 alphanumeric characters (hyphen/dot allowed).")
        return v.strip().upper()

@router.post("/analyze")
def run_analysis(req: AnalyzeRequest):
    result = pipeline_analyzer.run_full_pipeline(req.symbol)
    save_analysis_log(result)
    return result

@router.get("/analysis/{symbol}")
def get_analysis(symbol: str, timeframe: str = "1y"):
    clean_sym = symbol.strip().upper()
    if not SYMBOL_REGEX.match(clean_sym):
        raise HTTPException(status_code=400, detail="Invalid stock symbol format.")

    clean_tf = timeframe.strip().lower()
    if clean_tf not in TIMEFRAME_MAP:
        raise HTTPException(status_code=400, detail=f"Invalid timeframe '{timeframe}'. Supported timeframes: 30d, 3m, 6m, 1y, 3y, 5y")

    normalized_tf = TIMEFRAME_MAP[clean_tf]
    result = pipeline_analyzer.run_full_pipeline(clean_sym, timeframe=normalized_tf)
    save_analysis_log(result)
    return result
