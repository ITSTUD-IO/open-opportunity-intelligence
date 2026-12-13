"""PostgreSQL integration tests. Run manually with TEST_DATABASE_URL set."""
import importlib.util
import os
import unittest
import uuid
import json
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import psycopg
except ImportError:
    psycopg = None

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("storage", ROOT / "packages/collectors/storage.py")
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


@unittest.skipUnless(psycopg and os.environ.get("TEST_DATABASE_URL"), "Requires psycopg and TEST_DATABASE_URL")
class StorageIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = psycopg.connect(os.environ["TEST_DATABASE_URL"])
        storage.initialize(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_lifecycle_and_idempotency(self):
        board = "test_" + uuid.uuid4().hex[:16]
        job = {"id": uuid.uuid4().hex, "source": "greenhouse", "board": board,
               "source_job_id": "1", "title": "Platform Engineer",
               "url": "https://example.org/jobs/1", "location": "Remote",
               "raw": {"id": 1, "title": "Platform Engineer"}}
        self.assertEqual(storage.upsert_snapshot(self.conn, "greenhouse", board, [job])["created"], 1)
        self.assertEqual(storage.upsert_snapshot(self.conn, "greenhouse", board, [job])["unchanged"], 1)
        changed = {**job, "title": "Senior Platform Engineer", "raw": {"id": 1, "title": "Senior Platform Engineer"}}
        self.assertEqual(storage.upsert_snapshot(self.conn, "greenhouse", board, [changed])["changed"], 1)
        self.assertEqual(storage.upsert_snapshot(self.conn, "greenhouse", board, [])["closed"], 1)
        self.assertEqual(storage.upsert_snapshot(self.conn, "greenhouse", board, [changed])["reopened"], 1)
        with self.conn.cursor() as cur:
            cur.execute("SELECT event_type FROM job_events WHERE posting_id=%s ORDER BY id", (job["id"],))
            self.assertEqual([row[0] for row in cur.fetchall()], ["created", "changed", "closed", "reopened"])

    def test_failed_snapshot_rolls_back(self):
        board = "test_" + uuid.uuid4().hex[:16]
        job = {"id": uuid.uuid4().hex, "source": "greenhouse", "board": board,
               "source_job_id": "1", "title": "Engineer", "url": "https://example.org/1",
               "location": "Remote", "raw": {}}
        with self.assertRaises(ValueError):
            storage.upsert_snapshot(self.conn, "greenhouse", board, [job, job])
        with self.conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM job_postings WHERE id=%s", (job["id"],))
            self.assertEqual(cur.fetchone()[0], 0)

    def test_opportunity_cli_preserves_role_locations(self):
        board = "test_cli_" + uuid.uuid4().hex[:16]
        jobs = [{"id": uuid.uuid4().hex, "source": "greenhouse", "board": board,
                 "source_job_id": str(i), "title": "Cloud Engineer",
                 "url": "https://example.org/" + str(i), "location": location,
                 "raw": {"content": "Build AWS services.", "internal_job_id": 42}}
                for i, location in enumerate(("Berlin", "Vienna"))]
        with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
            storage.upsert_snapshot(conn, "greenhouse", board, jobs)
        with tempfile.TemporaryDirectory() as output:
            report = Path(output) / "report.json"
            env = dict(os.environ, DATABASE_URL=os.environ["TEST_DATABASE_URL"])
            for board_args in (["--board", board], []):
                with self.subTest(board_args=board_args):
                    result = subprocess.run([sys.executable, "-m", "packages.signals.opportunity",
                        *board_args, "--json-out", str(report),
                        "--markdown-out", str(Path(output) / "report.md")],
                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    profiles = json.loads(report.read_text(encoding="utf-8"))["profiles"]
                    profile = next(p for p in profiles if p["board"] == board)
                    self.assertEqual(profile["roles_with_signals"], 1)
                    self.assertEqual(profile["postings_with_signals"], 2)
                    self.assertEqual(profile["score"], 35.71)
                    self.assertEqual(profile["evidence"]["cloud"][0]["role_locations"], ["Berlin", "Vienna"])
                    signals = subprocess.run([sys.executable, "-m", "packages.signals.rules", *board_args],
                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(signals.returncode, 0, signals.stderr)
                    group = next(g for g in json.loads(signals.stdout)["groups"] if g["board"] == board)
                    self.assertEqual(group["roles_with_signals"], 1)


if __name__ == "__main__":
    unittest.main()
