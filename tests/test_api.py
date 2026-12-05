import unittest

from fastapi.testclient import TestClient

from apps.api.main import app


class PublicApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_service_is_available_without_database_or_credentials(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "service": "open-opportunity-intelligence", "status": "ok"
        })

    def test_health_probe_returns_success(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_business_data_and_api_schema_are_not_public(self):
        for path in ("/opportunities", "/docs", "/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)


if __name__ == "__main__":
    unittest.main()
