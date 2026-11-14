import unittest
from engine.evidence_engine import build_evidence_report, _build_normalized_fact_report


class FakeEvidence:
    def __init__(self, value, source, evidence_type, evidence=None):
        self.value = value
        self.unit = None
        self.source = source
        self.source_priority = 2
        self.evidence_type = evidence_type
        self.evidence = evidence or {}


class EvidenceFactIntegrationTests(unittest.TestCase):
    def _record(self):
        return {
            "name": "Abrocitinib",
            "evidence": {
                "sources": [{"source": "DailyMed", "status": "success"}],
                "conflicts": [],
            },
            "pharmacodynamics": {
                "mechanism_of_action": [
                    FakeEvidence(
                        "JAK1 inhibitor", "ChEMBL", "curated",
                        {"action_type": "INHIBITOR",
                         "target_name": "Tyrosine-protein kinase JAK1",
                         "target_chembl_id": "CHEMBL2835",
                         "target_type": "SINGLE PROTEIN"},
                    )
                ]
            },
        }

    def test_report_contains_parallel_normalized_facts(self):
        report = build_evidence_report(self._record())
        self.assertEqual(report["evidence"]["total_records"], 1)
        self.assertIn("normalized_facts", report)
        self.assertEqual(
            report["normalized_facts"]["scope"],
            "derived_normalized_view_not_replacement_for_source_evidence",
        )
        self.assertEqual(report["normalized_facts"]["total_records"], 1)

    def test_original_evidence_inventory_count_is_unchanged(self):
        record = self._record()
        before = len(__import__(
            "engine.evidence_engine", fromlist=["collect_evidence_records"]
        ).collect_evidence_records(record))
        report = build_evidence_report(record)
        after = len(__import__(
            "engine.evidence_engine", fromlist=["collect_evidence_records"]
        ).collect_evidence_records(record))
        self.assertEqual(before, after)
        self.assertEqual(report["evidence"]["total_records"], before)

    def test_report_keeps_confidence_unassigned(self):
        report = build_evidence_report(self._record())
        self.assertIsNone(report["confidence"]["score"])
        self.assertEqual(report["confidence"]["label"], "not_assigned")


    def test_report_contains_comparison_candidate_summary(self):
        report = build_evidence_report(self._record())
        comparison = report["normalized_facts"]["comparison_candidates"]
        self.assertEqual(comparison["scope"], "cross_source_comparison_eligibility_only")
        self.assertEqual(comparison["automatic_conflict_detection"], "not_performed")
        self.assertEqual(comparison["candidate_pair_count"], 0)

    def test_review_required_records_are_retained(self):
        report = build_evidence_report(self._record())
        facts = report["normalized_facts"]["facts"]
        self.assertEqual(len(facts), 1)
        self.assertIn("original_value", facts[0])


if __name__ == "__main__":
    unittest.main()
