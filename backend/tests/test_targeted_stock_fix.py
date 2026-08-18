import unittest
import json
import logging
from fastapi.testclient import TestClient
from backend.main import app
from backend.data.yfinance_provider import YFinanceProvider

logging.basicConfig(level=logging.INFO)

class TestTargetedStockFix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.provider = YFinanceProvider()

    def test_1_search_tcs(self):
        resp = self.client.get("/api/stocks?q=TCS")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        stocks = data.get("stocks", [])
        symbols = [s["symbol"] for s in stocks]
        self.assertIn("TCS", symbols)

    def test_2_stock_details_tcs(self):
        resp = self.client.get("/api/stock/TCS")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["symbol"], "TCS")
        self.assertEqual(data["data_status"], "LATEST_AVAILABLE")
        self.assertIsNotNone(data["price"])
        self.assertGreater(data["price"], 0)

    def test_3_analysis_tcs(self):
        resp = self.client.get("/api/analysis/TCS")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["symbol"], "TCS")
        self.assertIn(data["status"], ["COMPLETE", "PARTIAL"])
        self.assertEqual(len(data.get("filters", {})), 9)

    def test_4_symbol_normalization(self):
        c1, yf1 = self.provider.normalize_symbol("TCS")
        self.assertEqual(c1, "TCS")
        self.assertEqual(yf1, "TCS.NS")

        c2, yf2 = self.provider.normalize_symbol("TCS.NS")
        self.assertEqual(c2, "TCS")
        self.assertEqual(yf2, "TCS.NS")

        c3, yf3 = self.provider.normalize_symbol("^NSEI")
        self.assertEqual(c3, "^NSEI")
        self.assertEqual(yf3, "^NSEI")

        c4, yf4 = self.provider.normalize_symbol("^CNXIT")
        self.assertEqual(c4, "^CNXIT")
        self.assertEqual(yf4, "^CNXIT")

    def test_5_watchlist_quotes(self):
        resp = self.client.get("/api/watchlist/quotes?symbols=TCS,TITAN,RELIANCE")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        wl = data.get("watchlist", [])
        self.assertEqual(len(wl), 3)
        for q in wl:
            self.assertEqual(q["data_status"], "LATEST_AVAILABLE")
            self.assertGreater(q["price"], 0)

    def test_6_index_constituents(self):
        resp = self.client.get("/api/indices/%5ECNXIT/constituents")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        consts = data.get("constituents", [])
        self.assertGreater(len(consts), 0)
        tcs_const = next((c for c in consts if c["symbol"] == "TCS"), None)
        self.assertIsNotNone(tcs_const)
        self.assertEqual(tcs_const["data_status"], "LATEST_AVAILABLE")
        self.assertGreater(tcs_const["price"], 0)

    def test_7_missing_info_metadata_does_not_break_price(self):
        info = self.provider.get_stock_info("TCS")
        self.assertEqual(info["data_status"], "LATEST_AVAILABLE")
        self.assertGreater(info["last_price"], 0)

    def test_8_cache_safety(self):
        # Valid cache entry
        YFinanceProvider._info_cache["TESTSYM"] = (1000, {"symbol": "TESTSYM", "last_price": 500.0, "data_status": "LATEST_AVAILABLE"})
        cached = self.provider.get_stock_info("TESTSYM")
        self.assertEqual(cached["last_price"], 500.0)

    def test_9_real_10_stocks_audit(self):
        target_stocks = [
            "TCS", "RELIANCE", "HDFCBANK", "MARUTI", "TITAN",
            "INFY", "ICICIBANK", "TATAMOTORS", "SBIN", "BHARTIARTL"
        ]
        print("\n==================================================")
        print("REAL 10 STOCKS DATA & ANALYSIS AUDIT")
        print("==================================================")
        for sym in target_stocks:
            stock_resp = self.client.get(f"/api/stock/{sym}").json()
            analysis_resp = self.client.get(f"/api/analysis/{sym}").json()
            
            p = stock_resp.get("price")
            pc = stock_resp.get("previous_close")
            ch = stock_resp.get("change")
            sec = stock_resp.get("sector")
            ind = stock_resp.get("industry")
            status = analysis_resp.get("status")

            print(f"[{sym}] Price: INR {p} | PrevClose: {pc} | Change: {ch} | Sector: {sec} | Industry: {ind} | Analysis: {status}")
            
            # If data_status is LATEST_AVAILABLE the price must be real and positive
            ds = stock_resp.get("data_status")
            if ds == "LATEST_AVAILABLE":
                self.assertIsNotNone(p)
                self.assertGreater(p, 0)
            else:
                # UNAVAILABLE is acceptable — we must never fabricate a price
                print(f"  NOTE: {sym} data_status={ds} — yfinance unavailable, NOT fabricating")
            # Analysis must either return content or gracefully report insufficient data
            self.assertIn(status, ["COMPLETE", "PARTIAL", "INSUFFICIENT_DATA", "UNAVAILABLE"])
        print("==================================================\n")

if __name__ == "__main__":
    unittest.main()
