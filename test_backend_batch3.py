import os
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import threading

from database.connection import connect_database
from database.health import database_health
from database.maintenance import backup_database
from webapp.server import create_server


class DatabaseHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "test.db"
        with closing(connect_database(self.db)) as conn:
            conn.executescript((Path(__file__).parent / "database" / "schema.sql").read_text(encoding="utf-8"))

    def tearDown(self):
        self.temp.cleanup()

    def test_connection_enables_foreign_keys_and_busy_timeout(self):
        with closing(connect_database(self.db, timeout=2)) as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 2000)

    def test_database_health_reports_ready_for_valid_schema(self):
        result = database_health(self.db)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["integrity"], "ok")
        self.assertTrue(result["schema_ready"])
        self.assertEqual(result["foreign_key_violations"], 0)

    def test_database_health_detects_foreign_key_violations(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("CREATE TABLE parent_record (id INTEGER PRIMARY KEY)")
            conn.execute(
                "CREATE TABLE child_record (parent_id INTEGER REFERENCES parent_record(id))"
            )
            conn.execute("INSERT INTO child_record(parent_id) VALUES (999)")
            conn.commit()
        result = database_health(self.db)
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["foreign_key_violations"], 1)

    def test_database_health_reports_missing_database(self):
        result = database_health(self.root / "missing.db")
        self.assertEqual(result["status"], "unavailable")
        self.assertFalse(result["database_exists"])

    def test_backup_contains_database_schema(self):
        destination = self.root / "backup" / "copy.db"
        backup_database(self.db, destination)
        with closing(sqlite3.connect(destination)) as conn:
            names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("medicine_profiles", names)
        with closing(sqlite3.connect(destination)) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_backup_replaces_existing_destination_with_verified_copy(self):
        destination = self.root / "backup" / "existing.db"
        destination.parent.mkdir(parents=True)
        with closing(sqlite3.connect(destination)) as conn:
            conn.execute("CREATE TABLE obsolete (value TEXT)")
            conn.commit()
        backup_database(self.db, destination)
        with closing(sqlite3.connect(destination)) as conn:
            names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("medicine_profiles", names)
        self.assertNotIn("obsolete", names)

    def test_backup_rejects_missing_source(self):
        with self.assertRaises(FileNotFoundError):
            backup_database(self.root / "missing.db", self.root / "backup.db")

    def test_backup_rejects_same_source_and_destination(self):
        with self.assertRaises(ValueError):
            backup_database(self.db, self.db)


class ApiSecurityHardeningTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_api_requires_bearer_token_when_auth_is_enabled(self):
        with patch.dict(os.environ, {"DHANVANTARI_AUTH_REQUIRED": "1", "DHANVANTARI_API_TOKEN": "x" * 40}):
            with self.assertRaises(HTTPError) as caught:
                urlopen(f"http://127.0.0.1:{self.port}/api/sources/registry", timeout=3)
            self.assertEqual(caught.exception.code, 401)

    def test_api_accepts_correct_bearer_token_when_auth_is_enabled(self):
        token = "test-token-" + "x" * 40
        request = Request(
            f"http://127.0.0.1:{self.port}/api/sources/registry",
            headers={"Authorization": f"Bearer {token}"},
        )
        with patch.dict(os.environ, {"DHANVANTARI_AUTH_REQUIRED": "1", "DHANVANTARI_API_TOKEN": token}):
            with urlopen(request, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
                self.assertEqual(response.status, 200)
                self.assertEqual(payload["status"], "success")

    def test_health_endpoint_remains_available_for_liveness(self):
        with patch.dict(os.environ, {"DHANVANTARI_AUTH_REQUIRED": "1", "DHANVANTARI_API_TOKEN": "x" * 40}):
            with urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=3) as response:
                self.assertEqual(response.status, 200)


if __name__ == "__main__":
    unittest.main()
