import urllib.request
import json
import sys

BASE_URL = "http://localhost:8000"

def test_endpoint(path, expected_code=200, check_str=None):
    url = f"{BASE_URL}{path}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=30) as resp:
            code = resp.getcode()
            body = resp.read().decode('utf-8')
            assert code == expected_code, f"Expected {expected_code}, got {code}"
            if check_str:
                assert check_str in body, f"Expected '{check_str}' in body for {path}"
            print(f"[PASS] {path} (HTTP {code})")
            return body
    except Exception as e:
        print(f"[FAIL] {path} - {e}")
        sys.exit(1)

print("========== RUNNING E2E HTTP INTEGRATION TESTS ==========")

# 1. HTML Pages served by FastAPI
test_endpoint("/", 200, "CLEANDATAFLOW Terminal 2.0")
test_endpoint("/stocks.html", 200, "NSE EQUITIES SCREENER")
test_endpoint("/analysis.html", 200, "STOCK ANALYSIS")
test_endpoint("/watchlist.html", 200, "WATCHLIST")
test_endpoint("/indices.html", 200, "INDICES & CONSTITUENT RESEARCH")
test_endpoint("/shared.js", 200, "getApiUrl")
test_endpoint("/shared.css", 200, "global-navbar")

# 2. Backend APIs
test_endpoint("/api/health", 200, "OPERATIONAL")
test_endpoint("/api/market-status", 200, "market_status")
test_endpoint("/api/sectors", 200, "sectors")
test_endpoint("/api/indices", 200, "NIFTY 50")
test_endpoint("/api/indices/%5ENSEI", 200, "NIFTY 50")
test_endpoint("/api/indices/%5ECNXIT/constituents", 200, "TCS")

stocks_json = test_endpoint("/api/stocks?q=TITAN", 200, "TITAN")
stocks_data = json.loads(stocks_json)
assert stocks_data.get("filtered_count", 0) > 0, "Expected TITAN in stock search"
print("[PASS] Search /api/stocks?q=TITAN found equity")

titan_quote = test_endpoint("/api/stock/TITAN", 200, "TITAN")
print("[PASS] Get quote /api/stock/TITAN")

watchlist_json = test_endpoint("/api/watchlist/quotes?symbols=TCS,TITAN,BAJFINANCE", 200, "watchlist")
wl_data = json.loads(watchlist_json)
assert len(wl_data.get("watchlist", [])) == 3, "Expected 3 watchlist quotes returned"
print("[PASS] Watchlist quotes /api/watchlist/quotes?symbols=TCS,TITAN,BAJFINANCE")

analysis_json = test_endpoint("/api/analysis/TCS", 200, "filters")
analysis_data = json.loads(analysis_json)
assert analysis_data.get("status") in ["COMPLETE", "PARTIAL"], f"Unexpected analysis status: {analysis_data.get('status')}"
assert len(analysis_data.get("filters", {})) == 9, "Expected exactly 9 filters in pipeline analysis"
assert "anomaly_history" in analysis_data, "Expected anomaly_history in analysis output"
print("[PASS] 9-filter pipeline analysis /api/analysis/TCS returned 9 filters successfully")

print("\nALL E2E HTTP INTEGRATION TESTS PASSED SUCCESSFULLY!")
