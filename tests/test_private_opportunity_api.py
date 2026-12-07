import os
import unittest
from unittest.mock import patch, MagicMock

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

    def test_valid_bearer_reads_and_scores_postings(self):
        cursor = MagicMock()
        cursor.fetchall.return_value = [(1, "greenhouse", "example", "Platform Engineer", "https://example.org/job", {})]
        connection = MagicMock()
        connection.__enter__.return_value.cursor.return_value.__enter__.return_value = cursor
        with patch.dict(os.environ, {"OPPORTUNITY_API_TOKEN": "test-secret", "DATABASE_URL": "postgresql://unused"}, clear=True):
            with patch("psycopg.connect", return_value=connection) as connect:
                with patch("packages.signals.opportunity.aggregate", return_value=[{"company": "Example"}]) as aggregate:
                    response = self.client.get("/internal/opportunities", headers={"Authorization": "Bearer test-secret"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["postings_analyzed"], 1)
        self.assertEqual(response.json()["profiles"], [{"company": "Example"}])
        connect.assert_called_once()
        aggregate.assert_called_once()

    def test_public_health_remains_available(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)
