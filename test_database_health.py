"""Readiness contract tests for SQLite database state."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from database.health import database_health


class DatabaseHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_missing_sqlite_database_is_unavailable(self):
        result = database_health(self.root / "missing.sqlite3")
        self.assertEqual(result["status"], "unavailable")
        self.assertFalse(result["database_exists"])
        self.assertFalse(result["schema_ready"])

    def test_existing_database_without_application_schema_is_degraded(self):
        path = self.root / "empty.sqlite3"
        with closing(sqlite3.connect(path)):
            pass
        result = database_health(path)
        self.assertEqual(result["status"], "degraded")
        self.assertTrue(result["database_exists"])
        self.assertFalse(result["schema_ready"])

    def test_database_with_application_schema_is_ready(self):
        path = self.root / "ready.sqlite3"
        schema = Path(__file__).resolve().parent / "database" / "schema.sql"
        with closing(sqlite3.connect(path)) as connection:
            connection.executescript(schema.read_text(encoding="utf-8"))
            connection.commit()
        result = database_health(path)
        self.assertEqual(result["status"], "ready")
        self.assertTrue(result["database_exists"])
        self.assertTrue(result["schema_ready"])
        self.assertEqual(result["integrity"], "ok")
        self.assertEqual(result["foreign_key_violations"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
