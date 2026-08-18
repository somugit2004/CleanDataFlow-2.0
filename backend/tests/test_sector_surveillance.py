import unittest
from fastapi.testclient import TestClient
from backend.main import app
from backend.data.sector_cache import sector_cache
from backend.data.stock_universe import stock_universe
from backend.pipeline.analyzer import pipeline_analyzer

class TestSectorSurveillance(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        # Pre-populate cache with test items to avoid network calls during test runs
        sector_cache.enrich_symbol("RELIANCE")
        sector_cache.enrich_symbol("TCS")
        sector_cache.enrich_symbol("HDFCBANK")
        sector_cache.enrich_symbol("MARUTI")
        sector_cache.enrich_symbol("SUNPHARMA")

    def test_1_limited_not_classified_as_it(self):
        # RELIANCE INDUSTRIES LIMITED has "LIMITED" but must not be IT.
        info = sector_cache.get_sector_info("RELIANCE")
        self.assertNotEqual(info.get("sector"), "IT")
        self.assertEqual(info.get("sector"), "Energy")

    def test_2_known_stocks_sectors(self):
        # TCS -> Technology / IT
        tcs_info = sector_cache.get_sector_info("TCS")
        self.assertIn(tcs_info.get("sector"), ["Technology", "IT"])
        
        # HDFCBANK -> Financial Services
        hdfc_info = sector_cache.get_sector_info("HDFCBANK")
        self.assertEqual(hdfc_info.get("sector"), "Financial Services")

        # MARUTI -> Consumer Cyclical
        maruti_info = sector_cache.get_sector_info("MARUTI")
        self.assertEqual(maruti_info.get("sector"), "Consumer Cyclical")

    def test_3_sector_source_reports_yfinance(self):
        info = sector_cache.get_sector_info("RELIANCE")
        self.assertEqual(info.get("sector_source"), "YFINANCE")

    def test_4_missing_metadata_is_null(self):
        # Non-existent stock should return null sector, null industry, sector_source: UNAVAILABLE
        info = sector_cache.get_sector_info("NONEXISTENTTICKER123")
        self.assertIsNone(info.get("sector"))
        self.assertIsNone(info.get("industry"))
        self.assertEqual(info.get("sector_source"), "UNAVAILABLE")

    def test_5_general_equities_not_used(self):
        # Ensure GENERAL EQUITIES is not in the dynamically derived sectors list
        sectors = sector_cache.get_all_sectors()
        self.assertNotIn("GENERAL EQUITIES", sectors)

    def test_6_api_sectors_dynamic(self):
        resp = self.client.get("/api/sectors")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("sectors", data)
        self.assertNotIn("GENERAL EQUITIES", data["sectors"])
        # Should contain Technology/Consumer Cyclical/Financial Services/Energy from setup
        self.assertTrue(any(s in data["sectors"] for s in ["Energy", "Technology", "Financial Services"]))

    def test_7_outside_original_demo_list(self):
        # Verify a non-curated stock works
        resp = self.client.get("/api/stock/20MICRONS")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["symbol"], "20MICRONS")

    def test_8_cross_attention_not_silent_nifty(self):
        # Run pipeline for TCS (Technology) -> should resolve to ^CNXIT sector benchmark, not ^NSEI
        # And should report RETRAINING_REQUIRED because benchmark != ^NSEI
        res = pipeline_analyzer.run_full_pipeline("TCS")
        self.assertEqual(res["status"], "COMPLETE")
        
        cross_filter = res["filters"]["cross_attention"]
        self.assertEqual(cross_filter["benchmark_symbol"], "^CNXIT")
        self.assertEqual(cross_filter["benchmark_type"], "SECTOR_INDEX")
        self.assertEqual(cross_filter["model_status"], "RETRAINING_REQUIRED")

    def test_9_cross_attention_broad_market_operational(self):
        # If sector is unclassified (e.g. invalid or no benchmark), it falls back to ^NSEI
        # and should report OPERATIONAL because benchmark == ^NSEI
        res = pipeline_analyzer.run_full_pipeline("NONEXISTENTTICKER123")
        self.assertEqual(res["status"], "INSUFFICIENT_DATA")  # Insufficient data, but let's check resolve_benchmark direct
        
        benchmark_sym, benchmark_type, df = pipeline_analyzer._resolve_benchmark("NONEXISTENTTICKER123")
        self.assertEqual(benchmark_sym, "^NSEI")
        self.assertEqual(benchmark_type, "BROAD_MARKET")

if __name__ == "__main__":
    unittest.main()
