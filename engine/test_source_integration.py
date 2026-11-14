import unittest

from engine.source_integration import (
    build_source_integration_report,
    get_source_registry,
)


class SourceIntegrationRegistryTests(unittest.TestCase):
    def test_registry_documents_eight_external_and_one_local_source(self):
        registry = get_source_registry()
        self.assertIn("RxNorm / Identity Resolver", registry)
        self.assertIn("PubChem", registry)
        self.assertIn("ChEMBL", registry)
        self.assertIn("DailyMed", registry)
        self.assertIn("openFDA", registry)
        self.assertIsNone(registry["Experimental LogD Dataset"]["base_url"])

    def test_registry_is_returned_as_defensive_copy(self):
        first = get_source_registry()
        first["PubChem"]["role"] = "changed"
        self.assertNotEqual(get_source_registry()["PubChem"]["role"], "changed")

    def test_report_distinguishes_retrieval_from_evidence_absence(self):
        report = build_source_integration_report([
            {"source": "PubChem", "status": "success", "source_url": "https://example.invalid"},
            {"source": "DailyMed", "status": "no_evidence"},
            {"source": "ChEMBL", "status": "error", "message": "timeout"},
            {"source": "Mystery", "status": "unexpected_status"},
        ])
        self.assertEqual(report["source_count"], 4)
        self.assertEqual(report["retrieved_count"], 1)
        self.assertEqual(report["error_count"], 1)
        self.assertEqual(report["status_counts"]["no_evidence"], 1)
        self.assertEqual(report["sources"][-1]["status"], "unknown")
        self.assertTrue(report["interpretation_limits"])

    def test_empty_source_list_is_not_assessed(self):
        report = build_source_integration_report([])
        self.assertEqual(report["status"], "not_assessed")
        self.assertEqual(report["source_count"], 0)


if __name__ == "__main__":
    unittest.main()
