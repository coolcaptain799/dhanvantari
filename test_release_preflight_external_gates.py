"""Regression tests for operator-only release gates.

These checks ensure repository configuration cannot silently certify live sources,
clinical review, hosting protection, or backup/restore without explicit evidence.
"""
import json
import unittest

from tools.release_preflight import evaluate_release_preflight


class ReleasePreflightExternalGateTests(unittest.TestCase):
    def test_operator_confirmations_only_clear_their_own_gates(self):
        report = evaluate_release_preflight(
            {
                "DHANVANTARI_HOST": "127.0.0.1",
                "DHANVANTARI_EDGE_RATE_LIMIT_CONFIRMED": "true",
                "DHANVANTARI_BACKUP_RESTORE_CONFIRMED": "yes",
            },
            database_status={"status": "ready", "backend": "sqlite"},
            migration_versions=[],
        )
        checks = {item["check"]: item for item in report["checks"]}
        self.assertEqual(checks["hosting_edge_protection"]["status"], "pass")
        self.assertEqual(checks["backup_restore_drill"]["status"], "pass")
        self.assertEqual(checks["live_external_sources"]["status"], "warning")
        self.assertEqual(checks["independent_clinical_review"]["status"], "warning")
        self.assertEqual(report["status"], "configuration_passed_with_pending_gates")

    def test_absent_operator_evidence_keeps_external_gates_pending(self):
        report = evaluate_release_preflight(
            {"DHANVANTARI_HOST": "127.0.0.1"},
            database_status={"status": "ready", "backend": "sqlite"},
            migration_versions=[],
        )
        checks = {item["check"]: item for item in report["checks"]}
        self.assertEqual(checks["hosting_edge_protection"]["status"], "warning")
        self.assertEqual(checks["backup_restore_drill"]["status"], "warning")
        self.assertEqual(checks["live_external_sources"]["status"], "warning")
        self.assertEqual(checks["independent_clinical_review"]["status"], "warning")

    def test_operator_gate_report_does_not_echo_environment_secrets(self):
        secret = "do-not-disclose-this-value"
        report = evaluate_release_preflight(
            {
                "DHANVANTARI_HOST": "127.0.0.1",
                "DHANVANTARI_API_TOKEN": secret,
                "DHANVANTARI_SESSION_SECRET": secret + "-session",
                "DATABASE_URL": "postgresql://user:password@private.example/db?sslmode=require",
            },
            database_status={"status": "ready", "backend": "sqlite"},
            migration_versions=[],
        )
        rendered = json.dumps(report)
        for value in (secret, "private.example", "user:password", "postgresql://"):
            self.assertNotIn(value, rendered)


if __name__ == "__main__":
    unittest.main()
