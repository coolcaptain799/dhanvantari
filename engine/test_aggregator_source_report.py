import unittest
from unittest.mock import patch

from database.drug_record import DrugRecord
from engine.aggregator import _finalize_evidence_assessment


class AggregatorSourceReportTests(unittest.TestCase):
    def test_finalization_attaches_source_integration_without_clinical_confidence(self):
        record = DrugRecord()
        record.evidence["sources"] = [
            {"source": "RxNorm / Identity Resolver", "status": "success"},
            {"source": "PubChem", "status": "error", "message": "timeout"},
            {"source": "PubChem PUG-View", "status": "success"},
            {"source": "DailyMed", "status": "no_evidence"},
        ]
        with patch("engine.aggregator.build_evidence_report", return_value={"status": "built"}):
            _finalize_evidence_assessment(record)
        report = record.evidence["source_integration"]
        self.assertEqual(report["source_count"], 4)
        self.assertEqual(report["retrieved_count"], 2)
        self.assertEqual(report["error_count"], 1)
        pug_view = next(
            item for item in report["sources"]
            if item["source"] == "PubChem PUG-View"
        )
        self.assertEqual(pug_view["provider"], "NCBI PubChem PUG-View")
        self.assertEqual(record.evidence["confidence"], "not_assigned")


if __name__ == "__main__":
    unittest.main()
