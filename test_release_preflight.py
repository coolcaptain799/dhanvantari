import unittest

from tools.release_preflight import evaluate_release_preflight


GOOD_ENV = {
    "DHANVANTARI_ENV": "production",
    "DHANVANTARI_HOST": "0.0.0.0",
    "DHANVANTARI_ALLOW_REMOTE": "1",
    "DHANVANTARI_TLS_TERMINATED": "1",
    "DATABASE_URL": "postgresql://demo:secret@db.example.invalid/dhanvantari?sslmode=require",
    "DHANVANTARI_API_TOKEN": "a" * 40,
    "DHANVANTARI_WEB_PASSWORD": "web-password-strong",
    "DHANVANTARI_SESSION_SECRET": "s" * 48,
}


class ReleasePreflightTests(unittest.TestCase):
    def test_complete_production_configuration_has_no_configuration_blockers(self):
        report = evaluate_release_preflight(
            GOOD_ENV,
            database_status={"status": "ready", "backend": "postgresql"},
            migration_versions=["001"],
        )
        self.assertEqual(report["blocker_count"], 0)
        self.assertEqual(report["status"], "configuration_passed_with_pending_gates")
        self.assertEqual(report["database_backend"], "postgresql")

    def test_missing_secrets_and_sqlite_database_block_production(self):
        env = dict(GOOD_ENV)
        env["DATABASE_URL"] = "sqlite:///tmp/demo.db"
        env["DHANVANTARI_API_TOKEN"] = ""
        env["DHANVANTARI_WEB_PASSWORD"] = "short"
        env["DHANVANTARI_SESSION_SECRET"] = ""
        report = evaluate_release_preflight(
            env,
            database_status={"status": "ready", "backend": "sqlite"},
            migration_versions=[],
        )
        self.assertGreaterEqual(report["blocker_count"], 5)
        self.assertIn("production_requires_postgresql", [x["detail"] for x in report["checks"]])

    def test_non_loopback_host_requires_explicit_remote_binding(self):
        env = dict(GOOD_ENV)
        env["DHANVANTARI_ALLOW_REMOTE"] = "0"
        report = evaluate_release_preflight(
            env,
            database_status={"status": "ready", "backend": "postgresql"},
            migration_versions=["001"],
        )
        self.assertIn("non_loopback_binding_requires_explicit_allow_remote", [x["detail"] for x in report["checks"]])

    def test_tls_and_database_migration_are_required(self):
        env = dict(GOOD_ENV)
        env["DHANVANTARI_TLS_TERMINATED"] = "0"
        env["DATABASE_URL"] = "postgresql://demo:secret@db.example.invalid/dhanvantari"
        report = evaluate_release_preflight(
            env,
            database_status={"status": "ready", "backend": "postgresql"},
            migration_versions=[],
        )
        details = [x["detail"] for x in report["checks"]]
        self.assertIn("tls_termination_not_confirmed", details)
        self.assertIn("postgres_sslmode_require_or_stronger_required", details)
        self.assertIn("required_migration_001_missing", details)

    def test_session_secret_must_be_independent_of_api_token(self):
        env = dict(GOOD_ENV)
        env["DHANVANTARI_SESSION_SECRET"] = env["DHANVANTARI_API_TOKEN"]
        report = evaluate_release_preflight(
            env,
            database_status={"status": "ready", "backend": "postgresql"},
            migration_versions=["001"],
        )
        self.assertIn("session_secret_missing_short_or_reused", [x["detail"] for x in report["checks"]])

    def test_database_not_ready_blocks_production(self):
        report = evaluate_release_preflight(
            GOOD_ENV,
            database_status={"status": "degraded", "backend": "postgresql"},
            migration_versions=[],
        )
        self.assertIn("database_not_ready", [x["detail"] for x in report["checks"]])

    def test_preflight_output_never_contains_secret_values_or_database_host(self):
        report = evaluate_release_preflight(
            GOOD_ENV,
            database_status={"status": "ready", "backend": "postgresql"},
            migration_versions=["001"],
        )
        import json
        rendered = json.dumps(report)
        for value in ("postgresql://", "demo:secret@", "db.example.invalid", "a" * 40, "s" * 48, "web-password-strong"):
            self.assertNotIn(value, rendered)

    def test_local_development_does_not_require_production_secrets(self):
        report = evaluate_release_preflight(
            {"DHANVANTARI_HOST": "127.0.0.1"},
            database_status={"status": "unavailable", "backend": "sqlite"},
            migration_versions=[],
        )
        self.assertFalse(report["production_mode"])
        self.assertEqual(report["blocker_count"], 0)
        self.assertGreater(report["warning_count"], 0)


if __name__ == "__main__":
    unittest.main()
