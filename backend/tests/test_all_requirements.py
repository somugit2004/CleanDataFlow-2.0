import unittest
from fastapi.testclient import TestClient
from backend.main import app
from backend.pipeline.analyzer import pipeline_analyzer
from backend.data.market_calendar import get_nse_market_status
from backend.data.stock_universe import stock_universe
from backend.data.sector_cache import sector_cache

class TestAllRequirements(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        # Pre-populate cache with test items to ensure sectors are available dynamically
        sector_cache.enrich_symbol("RELIANCE")
        sector_cache.enrich_symbol("TCS")
        sector_cache.enrich_symbol("HDFCBANK")
        sector_cache.enrich_symbol("MARUTI")
        sector_cache.enrich_symbol("SUNPHARMA")

    def test_1_health_endpoint(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "OPERATIONAL")

    def test_2_market_status_endpoint(self):
        resp = self.client.get("/api/market-status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("market_status", data)
        self.assertIn("current_time_IST", data)
        self.assertIn("market_calendar_source", data)
        self.assertEqual(data["market_calendar_source"], "NSE_OFFICIAL_CALENDAR_2026")

    def test_3_official_nse_master_source_and_count(self):
        # 1. Verify obtained from official NSE equity segment CSV source
        resp = self.client.get("/api/stocks/master-info")
        self.assertEqual(resp.status_code, 200)
        info = resp.json()
        self.assertIn("archives.nseindia.com", info["source_url"])
        self.assertEqual(info["exchange"], "NSE")

        # 2. Verify universe is substantially larger than old curated lists (>= 1,500 active securities)
        active_count = info["total_active_equities"]
        self.assertGreaterEqual(active_count, 1500, f"Official NSE Master count {active_count} must be >= 1500 equities.")

    def test_4_dynamic_sectors_from_official_master(self):
        resp = self.client.get("/api/sectors")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["count"], 3)
        sectors = data["sectors"]
        # Sector taxonomy is now from yfinance (e.g. Energy, Technology, Financial Services, Consumer Cyclical, Healthcare)
        self.assertIn("Energy", sectors)
        self.assertIn("Technology", sectors)
        self.assertIn("Financial Services", sectors)

    def test_5_search_stocks_outside_nifty50_and_curated(self):
        # Verify searching for equities outside NIFTY 50 and outside old curated lists (e.g. 20MICRONS, 360ONE, 3IINFOLTD)
        test_symbols = ["20MICRONS", "360ONE", "3IINFOLTD"]
        for sym in test_symbols:
            resp = self.client.get(f"/api/stocks?q={sym}")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertGreaterEqual(data["filtered_count"], 1, f"Search for {sym} failed in official master.")
            matched = [s["symbol"] for s in data["stocks"]]
            self.assertIn(sym, matched)

    def test_6_quote_fetching_and_unavailable_handling(self):
        # Test quote endpoint for an equity outside NIFTY 50
        resp = self.client.get("/api/stock/360ONE")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["symbol"], "360ONE")
        self.assertIn("data_status", data)
        self.assertIn("source", data)
        
        if data["data_status"] == "UNAVAILABLE":
            self.assertIsNone(data["price"])
        else:
            self.assertEqual(data["source"], "YFINANCE")
            self.assertEqual(data["data_status"], "LATEST_AVAILABLE")

    def test_7_watchlist_quotes_broad_official_master(self):
        resp = self.client.get("/api/watchlist/quotes?symbols=20MICRONS,360ONE,3IINFOLTD,RELIANCE,SBIN")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["count"], 5)
        symbols = [s["symbol"] for s in data["watchlist"]]
        self.assertIn("20MICRONS", symbols)
        self.assertIn("360ONE", symbols)

    def test_8_official_9_filters_analysis(self):
        res = pipeline_analyzer.run_full_pipeline("RELIANCE")
        self.assertEqual(res["symbol"], "RELIANCE")
        self.assertEqual(res["status"], "COMPLETE")
        self.assertEqual(res["source"], "YFINANCE")
        self.assertEqual(res["data_status"], "LATEST_AVAILABLE")

        filters = res["filters"]
        self.assertEqual(len(filters), 9)

        # Assert Old Filters (OFI, OI-Volume, Price-OI) are ABSENT
        self.assertNotIn("ofi", filters)
        self.assertNotIn("oi_volume_spike_ratio", filters)
        self.assertNotIn("price_oi_divergence", filters)

        # Assert New Filters (Quality Health, Valuation Safety, Price Momentum) are PRESENT
        self.assertIn("quality_health", filters)
        self.assertIn("valuation_safety", filters)
        self.assertIn("price_momentum", filters)

        self.assertEqual(filters["quality_health"]["num"], "07")
        self.assertEqual(filters["valuation_safety"]["num"], "08")
        self.assertEqual(filters["price_momentum"]["num"], "09")

    def test_13_financial_sector_handling(self):
        res = pipeline_analyzer.run_full_pipeline("HDFCBANK")
        filters = res["filters"]
        f7 = filters.get("quality_health", {})
        self.assertEqual(f7.get("status"), "SECTOR_SPECIFIC")
        self.assertEqual(f7.get("applicable"), False)
        self.assertIsNone(f7.get("value"))

    def test_9_anomaly_history(self):
        res = pipeline_analyzer.run_full_pipeline("TCS")
        self.assertIn("anomaly_history", res)
        hist = res["anomaly_history"]
        self.assertIn("status", hist)
        if hist["status"] == "AVAILABLE":
            self.assertGreaterEqual(len(hist["timestamps"]), 5)
            self.assertGreaterEqual(len(hist["scores"]), 5)
            self.assertIn("prices", hist)
            self.assertEqual(hist["threshold"], 60.0)

    def test_10_indices_api(self):
        # 1. Test List Indices
        resp = self.client.get("/api/indices")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["count"], 5)
        symbols = [idx["symbol"] for idx in data["indices"]]
        self.assertIn("^NSEI", symbols)
        self.assertIn("^CNXIT", symbols)
        self.assertIn("^NSEBANK", symbols)

        # 2. Test Index Details & Breadth
        resp = self.client.get("/api/indices/%5ENSEI") # ^NSEI URL encoded
        self.assertEqual(resp.status_code, 200)
        idx_details = resp.json()
        self.assertEqual(idx_details["name"], "NIFTY 50")
        self.assertIn("breadth", idx_details)
        self.assertIn("history", idx_details)

        # 3. Test Index Constituents
        resp = self.client.get("/api/indices/%5ECNXIT/constituents") # ^CNXIT URL encoded
        self.assertEqual(resp.status_code, 200)
        const_data = resp.json()
        self.assertGreaterEqual(const_data["count"], 5)
        const_symbols = [c["symbol"] for c in const_data["constituents"]]
        self.assertIn("TCS", const_symbols)
        self.assertIn("INFY", const_symbols)

    def test_11_ticker_speed_120s(self):
        # Verify ticker animation duration is configured to 120s in shared.css
        with open("shared.css", "r", encoding="utf-8") as f:
            css_content = f.read()
        self.assertIn("120s", css_content)
        self.assertIn("animation: globalTickerAnim 120s linear infinite;", css_content)

    def test_12_anomaly_markers_contract(self):
        res = pipeline_analyzer.run_full_pipeline("TCS")
        hist = res.get("anomaly_history", {})
        self.assertEqual(hist.get("status"), "AVAILABLE")
        self.assertIn("anomalies", hist)
        self.assertIn("anomalies_count", hist)
        self.assertEqual(hist["threshold"], 60.0)

if __name__ == "__main__":
    unittest.main()
