"""
TEST SCRIPT FOR STOCK ANALYSIS SEARCH AND ANALYSIS API ENDPOINTS
"""
import urllib.request
import json
import time

time.sleep(2)

queries = ['tcs', 'titan', 'infosys', 'infy', 'zomato', 'reliance', 'hdfcbank', 'maruti', 'dixon', 'sunpharma', 'nonsenseXYZ123']

print("======================================================================")
print("1. VERIFYING /api/stocks SEARCH API FOR ALL REQUIRED QUERIES")
print("======================================================================")

for q in queries:
    url = f"http://localhost:8000/api/stocks?q={q}&limit=3"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            data = json.loads(r.read().decode())
            stocks = data.get("stocks", [])
            matches = [f"{s['symbol']} ({s['company_name']})" for s in stocks]
            status_str = f"Found {len(stocks)} matches: {matches}" if stocks else "NO NSE SECURITIES FOUND"
            print(f"Query: {q:15s} -> {status_str}")
    except Exception as e:
        print(f"Query: {q:15s} -> ERROR: {e}")

analysis_symbols = ['TCS', 'TITAN', 'RELIANCE', 'INFY', 'HDFCBANK', 'MARUTI', 'ZOMATO', 'DIXON', 'SUNPHARMA']

print("\n======================================================================")
print("2. VERIFYING /api/analysis/{symbol} FOR ALL REQUIRED STOCKS")
print("======================================================================")

for sym in analysis_symbols:
    url = f"http://localhost:8000/api/analysis/{sym}"
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            data = json.loads(r.read().decode())
            status = data.get("status")
            price = data.get("current_price")
            risk = data.get("risk_analysis", {}).get("risk_level")
            print(f"Symbol: {sym:12s} -> Status: {status} | Price: INR {price} | Risk Level: {risk}")
    except Exception as e:
        print(f"Symbol: {sym:12s} -> ERROR: {e}")
