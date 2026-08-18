import unittest
from fastapi.testclient import TestClient
from backend.main import app

class TestHealthAndAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_check(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "OPERATIONAL")

    def test_list_stocks(self):
        response = self.client.get("/api/stocks")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreater(data["count"], 0)

if __name__ == "__main__":
    unittest.main()
