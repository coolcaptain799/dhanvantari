import unittest
from engine.clinical_ddi_interpretation import interpret_pairwise_dailymed_evidence


class ClinicalDDIInterpretationTests(unittest.TestCase):
    def test_pair_specific_pk_is_reported_without_overstating_inconclusive_identity(self):
        identity = {
            "perpetrator": {"ddi_identity_eligible": True, "molecular_identity": {"status": "matched"}},
            "affected": {"ddi_identity_eligible": True, "molecular_identity": {"status": "inconclusive"}},
        }
        attribution = {"clinical_pk_evidence": {"evidence": [
            {"category": "pair_specific_clinical_pk", "duplicate_group_id": "m1"},
            {"category": "pair_specific_clinical_pk", "duplicate_group_id": "m1"},
            {"category": "pair_specific_clinical_pk", "duplicate_group_id": "m2"},
        ]}}
        result = interpret_pairwise_dailymed_evidence(identity, attribution, "retrieved_for_review")
        self.assertEqual(result["pairwise_conclusion"], "pair_specific_pk_evidence_identity_inconclusive")
        self.assertEqual(result["evidence_summary"]["pair_specific_pk_record_count"], 3)
        self.assertEqual(result["evidence_summary"]["pair_specific_pk_unique_measurement_count"], 2)
        self.assertEqual(result["evidence_summary"]["pair_specific_pk_duplicate_record_count"], 1)

    def test_structurally_matched_pair_can_report_pk_effect_documented(self):
        identity = {role: {"ddi_identity_eligible": True, "molecular_identity": {"status": "matched"}}
                    for role in ("perpetrator", "affected")}
        attribution = {"clinical_pk_evidence": {"evidence": [{"category": "pair_specific_clinical_pk"}]}}
        result = interpret_pairwise_dailymed_evidence(identity, attribution, "retrieved_for_review")
        self.assertEqual(result["pairwise_conclusion"], "pair_specific_pk_effect_documented")

    def test_cyp_mechanism_alone_is_not_called_a_confirmed_interaction(self):
        identity = {role: {"ddi_identity_eligible": True, "molecular_identity": {"status": "matched"}}
                    for role in ("perpetrator", "affected")}
        attribution = {"partners": {"perpetrator": {"category_counts": {"partner_specific_cyp_mechanism": 1}}}}
        result = interpret_pairwise_dailymed_evidence(identity, attribution, "retrieved_for_review")
        self.assertEqual(result["pairwise_conclusion"], "mechanistic_evidence_only")

    def test_identity_conflict_restricts_interpretation(self):
        identity = {"perpetrator": {"status": "identity_conflict", "ddi_identity_eligible": False},
                    "affected": {"ddi_identity_eligible": True}}
        result = interpret_pairwise_dailymed_evidence(identity, {}, "retrieved_for_review")
        self.assertEqual(result["pairwise_conclusion"], "identity_conflict")

    def test_empty_retrieval_is_not_a_negative_interaction_finding(self):
        identity = {role: {"ddi_identity_eligible": True, "molecular_identity": {"status": "matched"}}
                    for role in ("perpetrator", "affected")}
        result = interpret_pairwise_dailymed_evidence(identity, {}, "retrieved_for_review")
        self.assertEqual(result["pairwise_conclusion"], "no_pair_specific_evidence_identified")
        self.assertTrue(any("not proof" in item for item in result["limitations"]))


if __name__ == "__main__":
    unittest.main()
