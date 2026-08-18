import unittest
from backend.pipeline.analyzer import pipeline_analyzer

class TestPipelineAnalyzer(unittest.TestCase):
    def test_stock_analysis_reliance(self):
        res = pipeline_analyzer.run_full_pipeline("RELIANCE")
        self.assertEqual(res["symbol"], "RELIANCE")
        self.assertIn("risk_analysis", res)
        self.assertIn("filters", res)
        self.assertEqual(len(res["filters"]), 9)

    def test_stock_analysis_tcs(self):
        res = pipeline_analyzer.run_full_pipeline("TCS")
        self.assertEqual(res["symbol"], "TCS")
        self.assertIn("risk_analysis", res)

    def test_stocks_not_identical(self):
        res_rel = pipeline_analyzer.run_full_pipeline("RELIANCE")
        res_tcs = pipeline_analyzer.run_full_pipeline("TCS")
        
        # Verify prices and scores are distinct
        self.assertNotEqual(res_rel["current_price"], res_tcs["current_price"])

if __name__ == "__main__":
    unittest.main()
