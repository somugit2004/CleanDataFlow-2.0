import unittest
from fastapi.testclient import TestClient
from backend.main import app

class SecurityAuditTestSuite(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    # 1. Path Traversal & Sensitive File Leakage Tests
    def test_path_traversal_attempts_blocked(self):
        traversal_paths = [
            "/../backend/main.py",
            "/../.env",
            "/..\\..\\.env",
            "/backend/config.py",
            "/analysis_storage.db",
            "/backend/data/nse_equity_master.json",
            "/.env",
            "/main.py"
        ]
        for path in traversal_paths:
            response = self.client.get(path)
            self.assertIn(response.status_code, [400, 403, 404], f"Path {path} should be blocked, got {response.status_code}")
            self.assertNotIn("YFINANCE_ENABLED", response.text)
            self.assertNotIn("import uvicorn", response.text)
            self.assertNotIn("sqlite3", response.text)

    # 2. XSS Payload & Malformed Symbol Tests
    def test_xss_payloads_in_symbol_rejected(self):
        xss_payloads = [
            "<script>alert(1)</script>",
            "\"><img src=x onerror=alert(1)>",
            "TCS' OR '1'='1",
            "TCS; DROP TABLE analysis_logs;--"
        ]
        for payload in xss_payloads:
            # Test Analysis API
            resp1 = self.client.get(f"/api/analysis/{payload}")
            self.assertIn(resp1.status_code, [400, 404], f"Expected 400 or 404 for XSS symbol in analysis, got {resp1.status_code}")
            self.assertNotIn("<script>", resp1.text)

            # Test Stock Quote API
            resp2 = self.client.get(f"/api/stock/{payload}")
            self.assertIn(resp2.status_code, [400, 404], f"Expected 400 or 404 for XSS symbol in quote, got {resp2.status_code}")
            self.assertNotIn("<script>", resp2.text)

    # 3. Invalid Timeframe Parameter Validation
    def test_invalid_timeframe_rejected(self):
        invalid_timeframes = ["100y", "invalid_tf", "../../../", "1d; DROP", "1000"]
        for tf in invalid_timeframes:
            resp = self.client.get(f"/api/analysis/TCS?timeframe={tf}")
            self.assertEqual(resp.status_code, 400, f"Expected 400 for invalid timeframe '{tf}', got {resp.status_code}")
            self.assertIn("Supported timeframes", resp.json().get("detail", ""))

    # 4. Out-of-bounds Limit & Pagination Validation
    def test_invalid_limit_and_page_bounds(self):
        resp1 = self.client.get("/api/stocks?limit=999999")
        self.assertEqual(resp1.status_code, 422, f"Expected 422 for limit > 500, got {resp1.status_code}")

        resp2 = self.client.get("/api/stocks?limit=0")
        self.assertEqual(resp2.status_code, 422, f"Expected 422 for limit < 1, got {resp2.status_code}")

    # 5. Watchlist Oversized List & Symbol Validation
    def test_watchlist_oversized_request(self):
        symbols_55 = ",".join(["TCS", "TITAN", "INFY", "RELIANCE", "HDFCBANK", "MARUTI", "ICICIBANK", "SBIN", "BHARTIARTL", "ITC"] * 6)
        resp = self.client.get(f"/api/watchlist/quotes?symbols={symbols_55}")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertLessEqual(data.get("count", 0), 50, "Watchlist API must cap requests to max 50 symbols")

    # 6. Security Headers Audit
    def test_security_headers_present(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        headers = resp.headers
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertEqual(headers.get("X-XSS-Protection"), "1; mode=block")
        self.assertEqual(headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertIn("Content-Security-Policy", headers)

    # 7. No Stack Trace Disclosure on Bad Requests
    def test_no_stack_trace_leakage(self):
        resp = self.client.get("/api/analysis/TCS?timeframe=invalid")
        self.assertEqual(resp.status_code, 400)
        self.assertNotIn("Traceback", resp.text)
        self.assertNotIn("File \"", resp.text)
        self.assertNotIn("python", resp.text.lower())

if __name__ == "__main__":
    unittest.main()
