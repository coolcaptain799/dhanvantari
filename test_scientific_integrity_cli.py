"""Command-line regression tests for the scientific-integrity audit."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.validate_scientific_integrity import main


class ScientificIntegrityAuditCliTests(unittest.TestCase):
    def test_default_database_argument_is_optional_and_report_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "reports" / "audit.json"
            with patch.object(sys, "argv", [
                "validate_scientific_integrity.py", "--root", str(root), "--output", str(output),
            ]):
                exit_code = main()
            self.assertEqual(exit_code, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["profile_count"], 0)
            self.assertEqual(report["report_schema_version"], "1.0")
            self.assertEqual(report["evidence_quality_summary"]["evidence_record_count"], 0)
            self.assertEqual(report["database_inventory"]["records_loaded"], 0)
            self.assertIn("no external retrieval", report["audit_scope"])
            self.assertTrue(output.read_bytes().endswith(b"\n"))

    def test_profile_discovery_excludes_adme_datasets_and_virtual_environments(self):
        from tools.validate_scientific_integrity import _load_profiles
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profiles" / "ibuprofen_profile.json"
            dataset = root / "pubchem_ibuprofen_adme.json"
            excluded = root / ".venv" / "lib" / "fake_profile.json"
            profile.parent.mkdir()
            excluded.parent.mkdir(parents=True)
            valid = {
                "schema_version": "2.0", "profile_type": "active_ingredient",
                "identity": {"generic_name": "ibuprofen", "ingredient_rxnorm_id": "5640"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {
                    "pregnancy": None, "lactation": None, "pediatric": None,
                    "geriatric": None, "renal": None, "hepatic": None,
                },
            }
            profile.write_text(json.dumps(valid), encoding="utf-8")
            dataset.write_text(json.dumps({"admet": {"prediction_status": "available"}}), encoding="utf-8")
            excluded.write_text(json.dumps(valid), encoding="utf-8")
            with patch("tools.validate_scientific_integrity.load_medicine_profiles",
                       return_value=({"records_loaded": 0}, [], [])):
                profiles, _, errors = _load_profiles(root, None, [])
            self.assertEqual([source for source, _ in profiles], ["profiles/ibuprofen_profile.json"])
            self.assertEqual(errors, [])

    def test_profile_discovery_order_is_deterministic(self):
        from tools.validate_scientific_integrity import _load_profiles
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("z_profile.json", "A_profile.json", "m_profile.json"):
                (root / name).write_text("{}", encoding="utf-8")
            with patch("tools.validate_scientific_integrity.load_medicine_profiles",
                       return_value=({"records_loaded": 0}, [], [])):
                profiles, _, _ = _load_profiles(root, None, [])
            self.assertEqual(
                [source for source, _ in profiles],
                ["A_profile.json", "m_profile.json", "z_profile.json"],
            )

    def test_invalid_evidence_field_types_fail_cli_and_are_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile_path = root / "example_profile.json"
            output = root / "reports" / "audit.json"
            profile_path.write_text(json.dumps({
                "schema_version": "2.0", "profile_type": "active_ingredient",
                "identity": {"generic_name": "example", "ingredient_rxnorm_id": "123"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {
                    "pregnancy": None, "lactation": None, "pediatric": None,
                    "geriatric": None, "renal": None, "hepatic": None,
                },
                "pharmacology": {"pharmacodynamics": {"mechanism": [{
                    "value": "example mechanism", "source": 123,
                    "evidence_type": "regulatory_label",
                    "evidence": {"source_url": "https://example.org/label"},
                }]}},
            }), encoding="utf-8")
            with patch.object(sys, "argv", [
                "validate_scientific_integrity.py", "--root", str(root),
                "--profile", str(profile_path), "--output", str(output),
            ]), patch(
                "tools.validate_scientific_integrity.load_medicine_profiles",
                return_value=({"records_loaded": 0}, [], []),
            ):
                exit_code = main()
            self.assertEqual(exit_code, 1)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["profile_count"], 1)
            self.assertEqual(report["invalid_evidence_record_count"], 1)
            self.assertEqual(report["evidence_integrity_failure_count"], 1)
            self.assertEqual(report["evidence_quality_summary"]["invalid_field_type_count"], 1)
            self.assertEqual(report["evidence_quality_summary"]["traceable_metadata_count"], 0)
            self.assertEqual(report["profiles"][0]["evidence_records"][0]["status"], "invalid_field_types")

    def test_report_only_mode_writes_findings_without_failing_ci(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile_path = root / "example_profile.json"
            output = root / "reports" / "audit.json"
            profile_path.write_text(json.dumps({
                "schema_version": "2.0", "profile_type": "active_ingredient",
                "identity": {"generic_name": "example", "ingredient_rxnorm_id": "123"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {
                    "pregnancy": None, "lactation": None, "pediatric": None,
                    "geriatric": None, "renal": None, "hepatic": None,
                },
                "pharmacology": {"pharmacodynamics": {"mechanism": [{
                    "value": "example", "evidence_type": "study",
                }]}},
            }), encoding="utf-8")
            with patch.object(sys, "argv", [
                "validate_scientific_integrity.py", "--root", str(root),
                "--profile", str(profile_path), "--output", str(output), "--report-only",
            ]), patch(
                "tools.validate_scientific_integrity.load_medicine_profiles",
                return_value=({"records_loaded": 0}, [], []),
            ):
                exit_code = main()
            self.assertEqual(exit_code, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["invalid_evidence_record_count"], 1)

    def test_explicit_database_url_is_passed_through_without_path_coercion(self):
        from tools.validate_scientific_integrity import _load_profiles
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("tools.validate_scientific_integrity.load_medicine_profiles") as loader:
                loader.return_value = ({"records_loaded": 0}, [], [])
                profiles, database, errors = _load_profiles(
                    root, "postgresql://user:pass@example.invalid/db", []
                )
            self.assertEqual(profiles, [])
            self.assertEqual(errors, [])
            self.assertEqual(database["records_loaded"], 0)
            self.assertEqual(loader.call_args.args[0], "postgresql://user:pass@example.invalid/db")
            self.assertEqual(loader.call_args.args[1], root / "data" / "dhanvantari.db")

    def test_nonstandard_json_numeric_constants_are_rejected_safely(self):
        from tools.validate_scientific_integrity import _decode_profile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad_profile.json"
            for constant in ("NaN", "Infinity", "-Infinity"):
                path.write_text('{"value":' + constant + '}', encoding="utf-8")
                with self.subTest(constant=constant):
                    with self.assertRaisesRegex(ValueError, "not valid UTF-16/UTF-8 JSON"):
                        _decode_profile(path)

    def test_non_standard_nan_in_profile_is_rejected_as_source_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile_path = root / "example_profile.json"
            output = root / "reports" / "audit.json"
            profile_path.write_text('{"schema_version":"2.0","unexpected":NaN}', encoding="utf-8")
            with patch.object(sys, "argv", [
                "validate_scientific_integrity.py", "--root", str(root),
                "--profile", str(profile_path), "--output", str(output),
            ]), patch(
                "tools.validate_scientific_integrity.load_medicine_profiles",
                return_value=({"records_loaded": 0}, [], []),
            ):
                exit_code = main()
            self.assertEqual(exit_code, 1)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["profile_count"], 0)
            self.assertEqual(report["source_error_count"], 1)
            self.assertEqual(report["source_errors"][0]["kind"], "profile_json")
            self.assertEqual(report["source_errors"][0]["error"], "profile is not valid UTF-16/UTF-8 JSON")
            self.assertNotIn("NaN", output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
