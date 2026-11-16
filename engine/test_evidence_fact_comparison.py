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


    def test_reciprocal_pk_exposure_facts_pair_by_affected_drug(self):
        pk = lambda source, affected: fact(
            source,
            domain="drug_drug_interactions",
            fact_id=(
                "ddi_pk_exposure_ratio:perpetrator:"
                + affected.casefold().replace(" ", "_")
                + ":aucinf:unspecified"
            ),
            affected_drug=affected,
            endpoint="AUCinf",
            interacting_drug=None,
        )
        report = build_fact_comparison_candidates(
            [pk("DailyMed", "substrate A"), pk("ChEMBL", "substrate A")],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 1)

    def test_reciprocal_pk_facts_for_different_affected_drugs_are_not_paired(self):
        def pk(source, affected, fact_id):
            return fact(
                source,
                domain="drug_drug_interactions",
                fact_id=fact_id,
                affected_drug=affected,
                endpoint="AUCinf",
            )
        report = build_fact_comparison_candidates(
            [
                pk("DailyMed", "substrate A", "ratio:perpetrator:substrate_a:aucinf"),
                pk("ChEMBL", "substrate B", "ratio:perpetrator:substrate_b:aucinf"),
            ],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 0)

    def test_eligibility_adapter_exception_fails_closed(self):
        report = build_fact_comparison_candidates(
            [fact("DailyMed"), fact("ChEMBL")],
            lambda *_: (_ for _ in ()).throw(RuntimeError("adapter failure")),
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 0)
        self.assertEqual(report["ineligible_pair_count"], 1)
        self.assertEqual(
            report["ineligible_pairs"][0]["eligibility"]["status"],
            "eligibility_evaluation_failed",
        )

    def test_malformed_eligibility_adapter_result_fails_closed(self):
        report = build_fact_comparison_candidates(
            [fact("DailyMed"), fact("ChEMBL")],
            lambda *_: {"status": "eligible"},
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 0)
        self.assertEqual(
            report["ineligible_pairs"][0]["eligibility"]["status"],
            "eligibility_evaluation_failed",
        )


    def test_actual_normalized_reciprocal_pk_records_are_comparable(self):
        from engine.evidence_fact_normalizer import normalize_evidence_record

        def normalized(source):
            return normalize_evidence_record(
                {
                    "value": 1.4,
                    "unit": "ratio",
                    "source": source,
                    "evidence_type": "clinical_pk_study",
                    "evidence": {
                        "perpetrator_drug": "Drug A",
                        "affected_drug": "Drug B",
                        "endpoint": "AUCinf",
                        "analyte": "parent",
                        "confidence_interval": [1.2, 1.6],
                    },
                },
                subject="Drug A",
            )

        report = build_fact_comparison_candidates(
            [normalized("DailyMed"), normalized("Clinical study")],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["eligible_pair_count"], 1)
        self.assertEqual(
            report["eligible_pairs"][0]["fact_id"],
            "ddi_pk_exposure_ratio:drug_a:drug_b:aucinf:parent",
        )



    def test_known_route_mismatch_is_ineligible(self):
        left = fact(
            "DailyMed",
            domain="pharmacokinetics",
            fact_id="adme:absorption:bioavailability",
            original_value="80",
            context={"route": "oral"},
        )
        right = fact(
            "PubChem",
            domain="pharmacokinetics",
            fact_id="adme:absorption:bioavailability",
            original_value="80",
            context={"route": "intravenous"},
        )
        report = build_fact_comparison_candidates(
            [left, right], assess_conflict_eligibility
        )
        self.assertEqual(report["candidate_pair_count"], 1)
        self.assertEqual(report["ineligible_pair_count"], 1)
        self.assertIn(
            "context_mismatch:route",
            report["ineligible_pairs"][0]["eligibility"]["reasons"],
        )

    def test_exact_duplicate_with_same_source_reference_is_suppressed_only_for_pairing(self):
        original = fact(
            "DailyMed",
            source_reference={"set_id": "spl-1", "spl_version": "2"},
            original_value="JAK1 inhibitor evidence",
            original_unit=None,
            evidence_type="regulatory_label",
            context={"population": "adults"},
        )
        duplicate = dict(original)
        independent_source = fact(
            "ChEMBL",
            source_reference={"record_id": "chembl-1"},
            evidence_type="curated",
            context={"population": "adults"},
        )
        report = build_fact_comparison_candidates(
            [original, duplicate, independent_source],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["normalized_fact_count"], 3)
        self.assertEqual(report["duplicate_records_suppressed_from_pairing"], 1)
        self.assertEqual(report["candidate_pair_count"], 1)

    def test_distinct_source_references_remain_distinct_candidates(self):
        first = fact(
            "DailyMed",
            source_reference={"set_id": "spl-1"},
            evidence_type="regulatory_label",
        )
        second = fact(
            "DailyMed",
            source_reference={"set_id": "spl-2"},
            evidence_type="regulatory_label",
        )
        other = fact(
            "ChEMBL",
            source_reference={"record_id": "chembl-1"},
            evidence_type="curated",
        )
        report = build_fact_comparison_candidates(
            [first, second, other], assess_conflict_eligibility
        )
        self.assertEqual(report["duplicate_records_suppressed_from_pairing"], 0)
        self.assertEqual(report["candidate_pair_count"], 2)

    def test_records_without_provenance_are_not_assumed_to_be_duplicates(self):
        first = fact("DailyMed")
        second = fact("DailyMed")
        other = fact("ChEMBL")
        report = build_fact_comparison_candidates(
            [first, second, other], assess_conflict_eligibility
        )
        self.assertEqual(report["duplicate_records_suppressed_from_pairing"], 0)
        self.assertEqual(report["candidate_pair_count"], 2)


    def test_source_name_case_and_whitespace_variants_are_same_provider(self):
        report = build_fact_comparison_candidates(
            [
                fact("DailyMed"),
                fact(" dailymed "),
                fact("ChEMBL"),
            ],
            assess_conflict_eligibility,
        )
        self.assertEqual(report["candidate_pair_count"], 2)
        self.assertEqual(report["duplicate_records_suppressed_from_pairing"], 0)
        pairs = report["eligible_pairs"] + report["ineligible_pairs"]
        self.assertTrue(
            all(
                {pair["source_a"].casefold(), pair["source_b"].casefold()}
                == {"dailymed", "chembl"}
                for pair in pairs
            )
        )

if __name__ == "__main__":
    unittest.main()
