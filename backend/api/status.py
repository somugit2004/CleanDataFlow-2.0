from fastapi import APIRouter
from backend.data.market_calendar import get_nse_market_status

router = APIRouter()

@router.get("/market-status")
def market_status_endpoint():
    return get_nse_market_status()
