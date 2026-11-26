"""Regression tests for read-only JSON and database-only audit modes across SQLite and PostgreSQL."""
import json
import os
import tempfile
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from database.connection import connect_database
from database.profile_repository import save_profile
from tools.database_audit import decode_stored_profile, load_medicine_profiles
from tools.audit_medicine_catalog import audit_catalog
from tools.validate_scientific_integrity import _load_profiles


def profile(name, rxid):
    return {
        "schema_version": "2.0",
        "profile_type": "active_ingredient",
        "identity": {"generic_name": name, "ingredient_rxnorm_id": rxid},
        "admet": {"prediction_status": "not_assessed"},
        "special_populations": {
            "pregnancy": None, "lactation": None, "pediatric": None,
            "geriatric": None, "renal": None, "hepatic": None,
        },
    }


class DatabaseAuditToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "audit.sqlite3"
        with closing(connect_database(self.db)) as connection:
            schema = (Path(__file__).parent / "database" / "schema.sql").read_text(encoding="utf-8")
            connection.executescript(schema)

    def tearDown(self):
        self.temp.cleanup()

    def test_sqlite_catalog_and_scientific_audits_read_saved_profile(self):
        item = profile("audit fixture", "RX-AUDIT-1")
        profile_id = save_profile(
            item, profile_type="active_ingredient", resolution_scope="ingredient",
            canonical_name="audit fixture", ingredient_rxnorm_id="RX-AUDIT-1",
            db_path=self.db,
        )
        inventory, rows, errors = load_medicine_profiles(self.db)
        self.assertTrue(inventory["table_found"])
        self.assertEqual(inventory["records"], 1)
        self.assertEqual(rows[0]["profile_id"], profile_id)
        self.assertEqual(decode_stored_profile(rows[0]["profile_json"]), item)
        self.assertEqual(errors, [])

        catalog = audit_catalog(self.root, self.db)
        database_item = next(x for x in catalog["profiles"] if x["source"] == f"database:{profile_id}")
        self.assertTrue(database_item["valid"])
        self.assertEqual(catalog["database_inventory"]["backend"], "sqlite")

        profiles, database, source_errors = _load_profiles(self.root, self.db, [])
        self.assertEqual(database["records_loaded"], 1)
        self.assertEqual(profiles[0][1], item)
        self.assertEqual(source_errors, [])

    def test_database_only_scientific_audit_skips_json_profile_files(self):
        database_profile = profile("database only fixture", "RX-DB-ONLY")
        profile_id = save_profile(
            database_profile, profile_type="active_ingredient",
            resolution_scope="ingredient", canonical_name="database only fixture",
            ingredient_rxnorm_id="RX-DB-ONLY", db_path=self.db,
        )
        (self.root / "json_only_profile.json").write_text(
            json.dumps(profile("json only fixture", "RX-JSON-ONLY")),
            encoding="utf-8",
        )

        profiles, database, errors = _load_profiles(
            self.root, self.db, [], database_only=True
        )
        self.assertEqual(database["records_loaded"], 1)
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0][0], f"database:{profile_id}")
        self.assertEqual(profiles[0][1], database_profile)
        self.assertEqual(errors, [])

    def test_missing_sqlite_database_is_not_created_by_audit(self):
        missing = self.root / "not-created.sqlite3"
        inventory, rows, errors = load_medicine_profiles(missing)
        self.assertFalse(missing.exists())
        self.assertFalse(inventory["exists"])
        self.assertEqual(rows, [])
        self.assertEqual(errors, [])

    def test_database_exception_details_do_not_leak_connection_strings(self):
        secret_dsn = "postgresql://user:secret@example.invalid/private"
        with patch("tools.database_audit.database_backend", return_value="postgresql"), patch(
            "tools.database_audit.connect_database", side_effect=RuntimeError(secret_dsn)
        ):
            inventory, rows, errors = load_medicine_profiles(secret_dsn)
        serialized = json.dumps({"inventory": inventory, "errors": errors})
        self.assertNotIn("secret", serialized)
        self.assertNotIn("example.invalid", serialized)
        self.assertEqual(rows, [])
        self.assertEqual(errors[0]["error"], "database_read_failed")

    def test_decode_stored_profile_accepts_jsonb_mapping(self):
        value = profile("mapping", "RX-MAP")
        self.assertEqual(decode_stored_profile(value), value)


class PostgreSQLAuditIntegrationTests(unittest.TestCase):
    def test_postgresql_jsonb_profile_is_visible_to_both_audit_tools(self):
        dsn = os.environ.get("TEST_DATABASE_URL")
        if not dsn:
            self.skipTest("TEST_DATABASE_URL is not configured")
        from database.migrate import migrate
        migrate()
        profile_id = str(uuid.uuid4())
        rxid = "RX-AUDIT-" + profile_id
        item = profile("postgres audit fixture", rxid)
        save_profile(
            item, profile_type="active_ingredient", resolution_scope="ingredient",
            canonical_name="postgres audit fixture", ingredient_rxnorm_id=rxid,
            profile_id=profile_id, db_path=dsn,
        )
        try:
            inventory, rows, errors = load_medicine_profiles(dsn)
            self.assertEqual(inventory["backend"], "postgresql")
            self.assertTrue(inventory["table_found"])
            self.assertTrue(any(row["profile_id"] == profile_id for row in rows))
            self.assertEqual(errors, [])

            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                catalog = audit_catalog(root, dsn)
                audited = next(x for x in catalog["profiles"] if x["source"] == f"database:{profile_id}")
                self.assertTrue(audited["valid"])
                profiles, database, source_errors = _load_profiles(root, dsn, [])
                self.assertEqual(database["backend"], "postgresql")
                self.assertTrue(any(source == f"database:{profile_id}" and value == item for source, value in profiles))
                self.assertEqual(source_errors, [])
        finally:
            with closing(connect_database(dsn)) as connection:
                with connection:
                    connection.execute("DELETE FROM medicine_profiles WHERE profile_id = ?", (profile_id,))


if __name__ == "__main__":
    unittest.main()
