from fastapi import APIRouter
from backend.api.stocks import router as stocks_router
from backend.api.analysis import router as analysis_router
from backend.api.status import router as status_router
from backend.api.watchlist import router as watchlist_router
from backend.api.indices import router as indices_router

api_router = APIRouter(prefix="/api")

@api_router.get("/health")
def health_check():
    return {
        "status": "OPERATIONAL",
        "system": "CleanDataFlow Terminal 2.0 Backend Engine",
        "pipeline": "Official 9-Filter Anomaly & Manipulation Detection Engine",
        "version": "2.4.0"
    }

api_router.include_router(status_router, tags=["Market Status"])
api_router.include_router(stocks_router, tags=["Stocks"])
api_router.include_router(analysis_router, tags=["Analysis"])
api_router.include_router(watchlist_router, tags=["Watchlist"])
api_router.include_router(indices_router, tags=["Indices"])
