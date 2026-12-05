import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from apps.api.main import app


class PrivateOpportunityApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_unconfigured_endpoint_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(self.client.get("/internal/opportunities").status_code, 503)

    def test_missing_or_invalid_bearer_is_rejected(self):
        with patch.dict(os.environ, {"OPPORTUNITY_API_TOKEN": "test-secret", "DATABASE_URL": "postgresql://unused"}, clear=True):
            self.assertEqual(self.client.get("/internal/opportunities").status_code, 401)
            self.assertEqual(self.client.get("/internal/opportunities", headers={"Authorization": "Bearer wrong"}).status_code, 401)

    def test_public_health_remains_available(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)
