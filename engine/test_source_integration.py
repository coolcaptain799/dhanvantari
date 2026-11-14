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

    def test_failure_aliases_are_counted_as_failures_not_unknown(self):
        report = build_source_integration_report([
            {"source": "RxNorm / Identity Resolver", "status": "source_error"},
            {"source": "PubChem", "status": "retrieval_error"},
            {"source": "DailyMed", "status": "timeout"},
            {"source": "ChEMBL", "status": "retrieval_incomplete"},
            {"source": "openFDA", "status": "partially_assessed"},
        ])
        self.assertEqual(report["failed_count"], 3)
        self.assertEqual(report["error_count"], 3)
        self.assertEqual(report["partial_count"], 2)
        self.assertEqual(report["status_counts"]["source_error"], 1)
        self.assertEqual(report["status_counts"]["retrieval_error"], 1)
        self.assertEqual(report["status_counts"]["timeout"], 1)

    def test_registered_source_exposes_base_url_and_limitations(self):
        report = build_source_integration_report([
            {"source": "PubChem", "status": "success"},
        ])
        source = report["sources"][0]
        self.assertEqual(
            source["source_base_url"],
            "https://pubchem.ncbi.nlm.nih.gov/rest/pug",
        )
        self.assertTrue(source["limitations"])


if __name__ == "__main__":
    unittest.main()
