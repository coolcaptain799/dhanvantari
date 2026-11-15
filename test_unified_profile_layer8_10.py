"""Layer 8-10 regression tests for unified profile coverage and full-stack hardening."""
import unittest
import io
from pathlib import Path
from unittest.mock import patch

from engine.unified_medicine_profile import build_unified_medicine_profile_summary
from webapp.server import _attach_unified_profile_summary, DhanvantariHandler


class UnifiedMedicineProfileSummaryTests(unittest.TestCase):
    def test_summary_reports_populated_domains_without_clinical_inference(self):
        record = {
            "identity": {"generic_name": "example"},
            "chemistry": {"molecular_formula": "C8H9NO2"},
            "physicochemical_properties": {"xlogp": 1.2},
            "physical_properties": {},
            "admet": {},
            "pharmacology": {"pharmacokinetics": {"absorption": {"bioavailability": "80%"}},
                             "pharmacodynamics": {}},
            "safety": {"clinical_safety_intelligence": {"records": [{"text": "warning"}]},
                       "clinical_dosing_intelligence": {}},
            "interactions": {"drug_drug": []},
            "special_populations": {},
            "evidence": {"sources": [{"source": "DailyMed", "status": "success"}]},
        }
        summary = build_unified_medicine_profile_summary(record)
        self.assertEqual(summary["summary_type"], "domain_coverage_only")
        self.assertEqual(summary["domains"]["identity"]["status"], "available")
        self.assertEqual(summary["domains"]["pharmacokinetics"]["status"], "available")
        self.assertEqual(summary["domains"]["admet"]["status"], "not_reported")
        self.assertTrue(summary["interpretation_policy"]["missing_data_is_not_a_negative_finding"])


    def test_metadata_only_admet_and_pd_do_not_count_as_scientific_coverage(self):
        record = {
            "admet": {
                "prediction_status": "not_assessed",
                "interpretation_policy": {
                    "predictions_are_not_experimental_measurements": True,
                    "missing_values_are_not_negative_findings": True,
                },
                "absorption": {"permeability": [], "transporters": [], "evidence": []},
                "toxicity": {"data_status": "not_assessed", "hepatotoxicity": [], "evidence": []},
            },
            "pharmacology": {
                "pharmacodynamics": {
                    "status": "not_assessed",
                    "data_coverage": {"mechanism_evidence": "not_assessed"},
                    "interpretation_policy": {"missing_values_are_not_negative_findings": True},
                    "chembl": {"status": "no_evidence", "mechanisms": [], "message": "No evidence"},
                    "dailymed": {"status": "error", "message": "Provider unavailable"},
                }
            },
        }
        summary = build_unified_medicine_profile_summary(record)
        self.assertEqual(summary["domains"]["admet"]["status"], "not_reported")
        self.assertEqual(summary["domains"]["pharmacodynamics"]["status"], "not_reported")

    def test_substantive_admet_observation_counts_as_available(self):
        record = {
            "admet": {
                "prediction_status": "partial",
                "absorption": {
                    "permeability": [{"endpoint": "Caco-2", "value": "high", "source": "PubChem"}],
                    "transporters": [],
                    "evidence": [{"source": "PubChem"}],
                },
                "toxicity": {"data_status": "not_assessed", "hepatotoxicity": [], "evidence": []},
            }
        }
        summary = build_unified_medicine_profile_summary(record)
        self.assertEqual(summary["domains"]["admet"]["status"], "available")
        self.assertEqual(summary["domains"]["admet"]["populated_fields"], ["absorption"])

    def test_empty_profile_does_not_claim_negative_findings(self):
        summary = build_unified_medicine_profile_summary({})
        self.assertEqual(summary["overall_status"], "not_assessed")
        self.assertEqual(summary["available_domain_count"], 0)
        self.assertEqual(summary["not_reported_domain_count"], summary["domain_count"])

    def test_source_statuses_are_counted(self):
        summary = build_unified_medicine_profile_summary({
            "evidence": {"sources": [
                {"source": "DailyMed", "status": "success"},
                {"source": "PubChem", "status": "error"},
                {"source": "openFDA", "status": "success"},
            ]}
        })
        self.assertEqual(summary["source_status_counts"], {"success": 2, "error": 1})

    def test_non_dictionary_profile_is_rejected(self):
        with self.assertRaises(TypeError):
            build_unified_medicine_profile_summary(None)

    def test_api_summary_attachment_preserves_original_domains(self):
        record = {"identity": {"generic_name": "example"}, "chemistry": {}}
        result = _attach_unified_profile_summary(record)
        self.assertIs(result, record)
        self.assertIn("unified_profile_summary", record)
        self.assertIn("identity", record)

    def test_security_headers_include_csp_and_frame_protection(self):
        handler = object.__new__(DhanvantariHandler)
        captured = {}
        handler.send_response = lambda status: captured.update(status=status)
        handler.send_header = lambda key, value: captured.setdefault("headers", {}).update({key: value})
        handler.end_headers = lambda: None
        handler.wfile = io.BytesIO()
        handler._send_bytes(200, b"ok", "text/plain")
        headers = captured["headers"]
        self.assertIn("Content-Security-Policy", headers)
        self.assertIn("object-src 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_frontend_contains_3d_viewer_and_no_recursive_ddi_installer(self):
        root = Path(__file__).resolve().parent
        html = (root / "webapp" / "static" / "index.html").read_text(encoding="utf-8")
        js = (root / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("3Dmol-min.js", html)
        self.assertIn("renderMolecularStructure(record)", js)
        self.assertNotIn("if (!form) return;\\n    installDdiChecker();", js)


if __name__ == "__main__":
    unittest.main()
