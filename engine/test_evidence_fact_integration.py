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

    def test_full_report_preserves_adme_value_unit_path_and_source_reference(self):
        record = {
            "identity": {"generic_name": "paracetamol"},
            "evidence": {"sources": [], "conflicts": []},
            "pharmacology": {
                "pharmacokinetics": {
                    "evidence": {
                        "absorption.bioavailability": [
                            {
                                "value": "95",
                                "unit": "%",
                                "source": "DailyMed",
                                "source_priority": 1,
                                "evidence_type": "regulatory_label",
                                "evidence": {
                                    "section": "12.3 Pharmacokinetics",
                                    "set_id": "spl-example-001",
                                    "spl_version": "4",
                                    "effective_date": "2026-01-15",
                                },
                            }
                        ]
                    }
                }
            },
        }

        report = build_evidence_report(record)
        facts = report["normalized_facts"]["facts"]

        self.assertEqual(len(facts), 1)
        fact = facts[0]
        self.assertEqual(fact["normalization_status"], "normalized_structured")
        self.assertEqual(fact["fact_id"], "adme:absorption:bioavailability")
        self.assertEqual(fact["subject"], "paracetamol")
        self.assertEqual(fact["original_value"], "95")
        self.assertEqual(fact["object"], "95")
        self.assertEqual(fact["original_unit"], "%")
        self.assertEqual(fact["unit"], "%")
        self.assertEqual(fact["source"], "DailyMed")
        self.assertEqual(
            fact["structural_path"],
            [
                "pharmacology",
                "pharmacokinetics",
                "evidence",
                "absorption.bioavailability",
                0,
            ],
        )
        self.assertEqual(
            fact["source_reference"],
            {
                "section": "12.3 Pharmacokinetics",
                "set_id": "spl-example-001",
                "spl_version": "4",
                "effective_date": "2026-01-15",
            },
        )

    def test_report_keeps_source_evidence_unchanged_after_normalization(self):
        source_item = {
            "value": ["There is no information available.", "95"],
            "unit": "%",
            "source": "DailyMed",
            "source_priority": 1,
            "evidence_type": "regulatory_label",
            "evidence": {"section": "12.3 Pharmacokinetics"},
        }
        record = {
            "identity": {"generic_name": "paracetamol"},
            "evidence": {"sources": [], "conflicts": []},
            "pharmacology": {
                "pharmacokinetics": {
                    "evidence": {"absorption.bioavailability": [source_item]}
                }
            },
        }
        before = repr(record)
        report = build_evidence_report(record)
        fact = report["normalized_facts"]["facts"][0]

        self.assertEqual(fact["normalization_status"], "normalized_structured")
        self.assertEqual(fact["original_value"], source_item["value"])
        self.assertEqual(repr(record), before)
        self.assertEqual(report["evidence"]["total_records"], 1)


if __name__ == "__main__":
    unittest.main()
