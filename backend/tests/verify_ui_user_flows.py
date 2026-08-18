import urllib.request
import json
import re
import sys
from html.parser import HTMLParser

BASE_URL = "http://localhost:8000"

class DOMIDExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.onclicks = set()
        self.oninputs = set()
        self.hrefs = set()

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        if "id" in attr_dict:
            self.ids.add(attr_dict["id"])
        if "onclick" in attr_dict:
            self.onclicks.add(attr_dict["onclick"])
        if "oninput" in attr_dict:
            self.oninputs.add(attr_dict["oninput"])
        if "href" in attr_dict:
            self.hrefs.add(attr_dict["href"])

def fetch_content(path):
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.getcode(), resp.read().decode('utf-8')

print("============================================================")
print("     STARTING COMPREHENSIVE UI & BROWSER FLOW AUDIT        ")
print("============================================================")

# 1. Audit Home Page (/)
code, index_html = fetch_content("/")
assert code == 200, "Home page failed to load"
parser = DOMIDExtractor()
parser.feed(index_html)
assert "main-nav" in parser.ids or 'class="global-nav-links"' in index_html, "Missing navbar"
assert "ticker-content" in parser.ids or 'global-ticker' in index_html, "Missing global ticker"
assert "stocks.html" in index_html, "Missing Stocks link"
assert "analysis.html" in index_html, "Missing Stock Analysis link"
assert "watchlist.html" in index_html, "Missing Watchlist link"
assert "indices.html" in index_html, "Missing Indices link"
print("[PASS] 1. Home Page UI Structure & Navigation Links Verified")

# 2. Audit Stocks Page Screener (/stocks.html)
code, stocks_html = fetch_content("/stocks.html")
assert code == 200
parser = DOMIDExtractor()
parser.feed(stocks_html)
assert "stock-search-input" in parser.ids, "Stocks page missing search input id 'stock-search-input'"
assert "categories" in parser.ids, "Stocks page missing sector dropdown id 'categories'"
assert "stocks-tbody" in parser.ids, "Stocks page missing table body id 'stocks-tbody'"
assert "analysis.html?symbol=" in stocks_html or "goToStockAnalysis" in stocks_html, "Stocks page must link to analysis.html with ?symbol="
print("[PASS] 2. Stocks Page Screener UI & Search Controls Verified")

# 3. Audit Analysis Page (/analysis.html)
code, analysis_html = fetch_content("/analysis.html")
assert code == 200
parser = DOMIDExtractor()
parser.feed(analysis_html)
assert "analysis-search-input" in parser.ids, "Analysis page missing search input id 'analysis-search-input'"
assert "analysis-search-results" in parser.ids, "Analysis page missing search results container id 'analysis-search-results'"
assert "handleAnalysisSearch" in analysis_html, "Analysis page missing handleAnalysisSearch handler"
assert "handleAnalysisSearchSubmit" in analysis_html, "Analysis page missing handleAnalysisSearchSubmit handler"
assert "selectStockForAnalysis" in analysis_html, "Analysis page missing selectStockForAnalysis handler"
assert "NO NSE SECURITIES FOUND" in analysis_html, "Analysis page missing 'NO NSE SECURITIES FOUND' fallback message"
assert "filters-container" in parser.ids, "Analysis page missing filters-container"
assert "data-completeness-display" in parser.ids, "Analysis page missing data-completeness-display"
assert "renderAnomalyHistoryChart" in analysis_html, "Analysis page missing renderAnomalyHistoryChart function"
assert "stockAnalysisBackendData" not in analysis_html, "FORBIDDEN: stockAnalysisBackendData mock dictionary found in analysis.html"
print("[PASS] 3. Analysis Page 9-Filter Structure & Search Autocomplete UI Verified")

# 4. Audit Watchlist Page (/watchlist.html)
code, watchlist_html = fetch_content("/watchlist.html")
assert code == 200
parser = DOMIDExtractor()
parser.feed(watchlist_html)
assert "watchlist-tbody" in parser.ids, "Watchlist page missing table body"
assert "modal-search-input" in parser.ids, "Watchlist page missing modal search input"
assert "addSelectedStockToWatchlist" in watchlist_html, "Watchlist missing add to watchlist action"
print("[PASS] 4. Watchlist Page Structure & Add Security Modal Verified")

# 5. Audit Indices Page (/indices.html)
code, indices_html = fetch_content("/indices.html")
assert code == 200
parser = DOMIDExtractor()
parser.feed(indices_html)
assert "SideNavBar" not in indices_html and 'w-20 hover:w-64 fixed left-0' not in indices_html, "FORBIDDEN: Competing left sidebar found in indices.html"
assert "global-navbar" in indices_html, "Indices page missing global navbar"
assert "index-search-input" in parser.ids, "Indices page missing index search bar"
assert "constituent-search-input" in parser.ids, "Indices page missing constituent search bar"
assert "indices-tabs-container" in parser.ids, "Indices page missing index tabs container"
assert "index-chart-container" in parser.ids, "Indices page missing index performance chart container"
assert "constituents-tbody" in parser.ids, "Indices page missing constituents table body"
assert "renderIndexHistoryChart" in indices_html, "Indices page missing renderIndexHistoryChart function"
print("[PASS] 5. Indices Page Clean Navigation & Interactive Chart Structure Verified")

# 6. Verify Backend Stock Universe Search Flow (Testing TCS, TITAN, INFY, ZOMATO, RELIANCE, HDFCBANK, MARUTI, DIXON, SUNPHARMA)
test_symbols = [("TCS", "TCS"), ("TITAN", "TITAN"), ("INFOSYS", "INFY"), ("ZOMATO", "ZOMATO"), ("RELIANCE", "RELIANCE"), ("HDFCBANK", "HDFCBANK"), ("MARUTI", "MARUTI"), ("DIXON", "DIXON"), ("SUNPHARMA", "SUNPHARMA")]
for query, expected_sym in test_symbols:
    code, res_json = fetch_content(f"/api/stocks?q={query}")
    assert code == 200
    data = json.loads(res_json)
    stocks = data.get("stocks", [])
    found = any(s["symbol"] == expected_sym for s in stocks)
    assert found, f"Stock search for '{query}' failed to return '{expected_sym}'"
    print(f"[PASS] 6. Search for '{query}' -> '{expected_sym}' in backend stock universe verified")

# 7. Verify Watchlist Quote API for Arbitrary Equities
code, res_json = fetch_content("/api/watchlist/quotes?symbols=TITAN,BAJFINANCE,MARUTI")
assert code == 200
wl_data = json.loads(res_json)
returned_syms = [item["symbol"] for item in wl_data.get("watchlist", [])]
for sym in ["TITAN", "BAJFINANCE", "MARUTI"]:
    assert sym in returned_syms, f"Watchlist API missing quote for '{sym}'"
print("[PASS] 7. Watchlist Quotes API verified for arbitrary securities (TITAN, BAJFINANCE, MARUTI)")

# 8. Verify Analysis Pipeline & Anomaly History for Arbitrary Securities
for sym in ["TITAN", "BAJFINANCE", "MARUTI"]:
    code, res_json = fetch_content(f"/api/analysis/{sym}")
    assert code == 200
    ana_data = json.loads(res_json)
    assert ana_data.get("symbol") == sym, f"Expected analysis symbol '{sym}'"
    filters = ana_data.get("filters", {})
    assert len(filters) == 9, f"Expected 9 filters for {sym}, got {len(filters)}"
    assert "anomaly_history" in ana_data, f"Expected anomaly_history for {sym}"
    print(f"[PASS] 8. Analysis 9-filter pipeline & Anomaly History verified for '{sym}'")

# 9. Verify Index Search & Index Details Flow (Flow C & D)
code, idx_list_json = fetch_content("/api/indices?q=IT")
assert code == 200
idx_list = json.loads(idx_list_json).get("indices", [])
assert any(i["symbol"] == "^CNXIT" for i in idx_list), "Index search for 'IT' failed to return NIFTY IT (^CNXIT)"
print("[PASS] 9. Index search /api/indices?q=IT verified")

# 10. Verify Index Constituents & Search
code, const_json = fetch_content("/api/indices/%5ECNXIT/constituents?q=TCS")
assert code == 200
const_list = json.loads(const_json).get("constituents", [])
assert any(c["symbol"] == "TCS" for c in const_list), "Constituent search for 'TCS' in NIFTY IT failed"
print("[PASS] 10. Index Constituent search for 'TCS' in NIFTY IT verified")

print("\n============================================================")
print("     ALL UI & BROWSER FLOW VERIFICATION CHECKS PASSED       ")
print("============================================================")
