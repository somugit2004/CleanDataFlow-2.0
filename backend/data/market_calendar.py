import datetime
from zoneinfo import ZoneInfo
from typing import Dict, Any

# NSE Official Trading Holidays 2026 (Sample Exchange Schedule)
NSE_HOLIDAYS_2026 = {
    "2026-01-26": "Republic Day",
    "2026-03-07": "Mahashivratri",
    "2026-03-25": "Holi",
    "2026-03-30": "Good Friday",
    "2026-04-14": "Dr. Baba Saheb Ambedkar Jayanti",
    "2026-04-21": "Ram Navami",
    "2026-05-01": "Maharashtra Day",
    "2026-08-15": "Independence Day",
    "2026-10-02": "Mahatma Gandhi Jayanti",
    "2026-10-20": "Dussehra",
    "2026-11-09": "Diwali Balipratipada",
    "2026-11-24": "Gurunanak Jayanti",
    "2026-12-25": "Christmas"
}

def get_nse_market_status() -> Dict[str, Any]:
    tz_kolkata = ZoneInfo("Asia/Kolkata")
    now_ist = datetime.datetime.now(tz_kolkata)
    
    date_str = now_ist.strftime("%Y-%m-%d")
    weekday = now_ist.weekday()  # 0=Mon, 5=Sat, 6=Sun
    time_val = now_ist.time()

    # Check Weekend
    if weekday in (5, 6):
        status = "CLOSED"
        session_name = "WEEKEND_CLOSED"
    # Check Holiday
    elif date_str in NSE_HOLIDAYS_2026:
        status = "HOLIDAY"
        session_name = f"HOLIDAY ({NSE_HOLIDAYS_2026[date_str]})"
    else:
        # Check NSE Session Timings (IST)
        t_0900 = datetime.time(9, 0)
        t_0915 = datetime.time(9, 15)
        t_1530 = datetime.time(15, 30)
        t_1540 = datetime.time(15, 40)
        t_1600 = datetime.time(16, 0)

        if t_0900 <= time_val < t_0915:
            status = "PRE_OPEN"
            session_name = "PRE_OPEN_SESSION"
        elif t_0915 <= time_val < t_1530:
            status = "OPEN"
            session_name = "NORMAL_TRADING_SESSION"
        elif t_1530 <= time_val < t_1540:
            status = "TRANSITION"
            session_name = "SESSION_TRANSITION"
        elif t_1540 <= time_val < t_1600:
            status = "CLOSING_SESSION"
            session_name = "CLOSING_SESSION"
        else:
            status = "CLOSED"
            session_name = "REGULAR_CLOSED"

    # Calculate Next Open
    next_day = now_ist + datetime.timedelta(days=1)
    if weekday == 4 and status == "CLOSED" and time_val >= datetime.time(16, 0): # Friday after close
        next_open_dt = (now_ist + datetime.timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0)
    elif weekday == 5: # Saturday
        next_open_dt = (now_ist + datetime.timedelta(days=2)).replace(hour=9, minute=0, second=0, microsecond=0)
    elif weekday == 6: # Sunday
        next_open_dt = (now_ist + datetime.timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    else:
        if time_val < datetime.time(9, 0):
            next_open_dt = now_ist.replace(hour=9, minute=0, second=0, microsecond=0)
        else:
            next_open_dt = (now_ist + datetime.timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)

    return {
        "market_status": status,
        "session_name": session_name,
        "current_time_IST": now_ist.isoformat(),
        "next_open": next_open_dt.isoformat(),
        "next_close": now_ist.replace(hour=15, minute=30, second=0, microsecond=0).isoformat(),
        "market_calendar_source": "NSE_OFFICIAL_CALENDAR_2026",
        "exchange": "NSE"
    }
