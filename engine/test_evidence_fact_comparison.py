import unittest

from engine.evidence_fact_comparison import build_fact_comparison_candidates
from engine.evidence_engine import assess_conflict_eligibility


def fact(source, **overrides):
    item = {
        "source": source,
        "subject": "abrocitinib",
        "domain": "mechanism_of_action",
        "normalization_status": "normalized_structured",
        "fact_id": "moa_target_action:inhibitor:chembl2835",
        "original_value": "JAK1 inhibitor evidence",
        "context": {"section": "pharmacodynamics"},
    }
    item.update(overrides)
    return item


class FactComparisonAdapterTests(unittest.TestCase):
    def test_same_fact_from_two_sources_becomes_eligible_candidate(self):
        report = build_fact_comparison_candidates(
            [fact("ChEMBL"), fact("DailyMed")],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 1)
        self.assertEqual(report["automatic_conflict_detection"], "not_performed")

    def test_same_source_is_not_independent_cross_source_pair(self):
        report = build_fact_comparison_candidates(
            [fact("ChEMBL"), fact("ChEMBL")],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 0)

    def test_different_subjects_are_not_paired(self):
        report = build_fact_comparison_candidates(
            [fact("ChEMBL"), fact("DailyMed", subject="another medicine")],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 0)

    def test_narrative_and_unclassified_records_are_excluded(self):
        report = build_fact_comparison_candidates(
            [
                fact("PubChem", normalization_status="narrative_only_review_required", fact_id=None),
                fact("DailyMed", normalization_status="unclassified_review_required", fact_id=None),
            ],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 0)
        self.assertEqual(report["excluded_record_counts"]["not_comparable_status"], 2)

    def test_individual_ddi_requires_interacting_drug(self):
        ddi = fact(
            "DailyMed",
            domain="drug_drug_interactions",
            fact_id="ddi_enzyme_interaction:inhibits:cyp3a4",
            interacting_drug=None,
        )
        report = build_fact_comparison_candidates(
            [ddi, fact("ChEMBL", domain="drug_drug_interactions",
                       fact_id="ddi_enzyme_interaction:inhibits:cyp3a4",
                       interacting_drug=None)],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 0)

    def test_class_level_ddi_is_kept_in_its_own_comparison_group(self):
        ddi_a = fact(
            "DailyMed", domain="drug_drug_interactions",
            normalization_status="normalized_class_level",
            fact_id="ddi_class_interaction:strong cyp2c19 inhibitors",
            predicate="class_level_interaction",
        )
        ddi_b = fact(
            "AnotherSource", domain="drug_drug_interactions",
            normalization_status="normalized_class_level",
            fact_id="ddi_class_interaction:strong cyp2c19 inhibitors",
            predicate="class_level_interaction",
        )
        report = build_fact_comparison_candidates(
            [ddi_a, ddi_b], assess_conflict_eligibility
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 1)
        self.assertEqual(report["eligible_pairs"][0]["domain"], "drug_drug_interactions")


if __name__ == "__main__":
    unittest.main()
