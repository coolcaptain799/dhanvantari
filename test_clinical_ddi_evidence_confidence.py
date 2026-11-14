import unittest

from engine.clinical_ddi_evidence_confidence import (
    assess_clinical_ddi_evidence_support,
)


def identity(molecular="matched", eligible=True, status="resolved"):
    return {
        "perpetrator": {
            "status": status, "ddi_identity_eligible": eligible,
            "molecular_identity": {"status": molecular},
        },
        "affected": {
            "status": "resolved", "ddi_identity_eligible": True,
            "molecular_identity": {"status": "matched"},
        },
    }


def recommendation(kind="avoid_concomitant_use", text="Avoid concomitant use of drug-a with drug-b.",
                   source="openFDA", set_id="SET-1", version="2"):
    return {
        "evidence": {
            "recommendation_type": kind,
            "recommendation": text,
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
            "source_provenance": {
                "source": source, "set_id": set_id,
                "version": version, "effective_time": "20261015",
            },
        }
    }


class ClinicalDDIEvidenceSupportTests(unittest.TestCase):
    def test_traceable_pair_specific_regulatory_recommendation_is_moderate(self):
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [recommendation()]}
        )
        self.assertEqual(result["evidence_support"], "moderate")
        self.assertEqual(result["record_counts"]["pair_specific_records"], 1)
        self.assertEqual(result["record_counts"]["pair_specific_records_with_complete_provenance"], 1)

    def test_management_category_without_both_named_drugs_is_not_pair_specific(self):
        incomplete = recommendation()
        del incomplete["evidence"]["affected_drug"]
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [incomplete]}
        )
        self.assertEqual(result["evidence_support"], "insufficient")
        self.assertEqual(result["record_counts"]["pair_specific_records"], 0)

    def test_identity_inconclusive_caps_support_at_limited(self):
        result = assess_clinical_ddi_evidence_support(
            identity(molecular="inconclusive"), {},
            {"avoid_concomitant_use": [recommendation()]}
        )
        self.assertEqual(result["evidence_support"], "limited")
        self.assertEqual(result["identity_status"], "identity_inconclusive")

    def test_identity_conflict_blocks_support(self):
        result = assess_clinical_ddi_evidence_support(
            identity(molecular="mismatch", eligible=False, status="identity_conflict"),
            {}, {"avoid_concomitant_use": [recommendation()]}
        )
        self.assertEqual(result["evidence_support"], "insufficient")
        self.assertEqual(result["identity_status"], "conflict")

    def test_identity_missing_blocks_support(self):
        result = assess_clinical_ddi_evidence_support(
            None, {}, {"avoid_concomitant_use": [recommendation()]}
        )
        self.assertEqual(result["evidence_support"], "insufficient")

    def test_no_records_is_insufficient_not_no_interaction(self):
        result = assess_clinical_ddi_evidence_support(identity(), {}, {})
        self.assertEqual(result["evidence_support"], "insufficient")
        self.assertEqual(result["record_counts"]["pair_specific_records"], 0)
        self.assertIn("not a probability", result["scope_limit"])

    def test_non_pair_specific_mechanism_does_not_count_as_pair_evidence(self):
        dailymed = {
            "evidence_attribution": {
                "partners": {"perpetrator": {"evidence": [{
                    "category": "general_cyp_pathway_information",
                    "partner_name_match": False,
                    "source_provenance": {"source": "DailyMed", "set_id": "D1",
                                          "spl_version": "3", "effective_date": "2026-01-01"},
                }]}}
            }
        }
        result = assess_clinical_ddi_evidence_support(identity(), dailymed, {})
        self.assertEqual(result["evidence_support"], "insufficient")

    def test_pair_specific_clinical_pk_with_provenance_is_strong(self):
        dailymed = {
            "evidence_attribution": {
                "clinical_pk_evidence": {"evidence": [{
                    "category": "pair_specific_clinical_pk",
                    "perpetrator_drug": "drug-a",
                    "affected_drug": "drug-b",
                    "source_provenance": {
                        "source": "DailyMed", "set_id": "D1",
                        "effective_date": "2026-01-01",
                    },
                }]}
            }
        }
        result = assess_clinical_ddi_evidence_support(identity(), dailymed, {})
        self.assertEqual(result["evidence_support"], "strong")

    def test_pair_specific_pk_without_provenance_is_limited(self):
        dailymed = {
            "evidence_attribution": {
                "clinical_pk_evidence": {"evidence": [{
                    "category": "pair_specific_clinical_pk",
                    "perpetrator_drug": "drug-a",
                    "affected_drug": "drug-b",
                }]}
            }
        }
        result = assess_clinical_ddi_evidence_support(identity(), dailymed, {})
        self.assertEqual(result["evidence_support"], "limited")

    def test_partner_name_match_in_label_section_is_not_pair_specific_clinical_evidence(self):
        dailymed = {
            "evidence_attribution": {
                "partners": {"perpetrator": {"evidence": [{
                    "category": "partner_named_in_label_section",
                    "partner_name_match": True,
                    "source_provenance": {
                        "source": "DailyMed", "set_id": "D1",
                        "spl_version": "1", "effective_date": "2025-01-01",
                    },
                }]}}
            }
        }
        result = assess_clinical_ddi_evidence_support(identity(), dailymed, {})
        self.assertEqual(result["evidence_support"], "insufficient")
        self.assertEqual(result["record_counts"]["pair_specific_records"], 0)

    def test_duplicate_records_do_not_become_independent_source_locators(self):
        rec1 = recommendation(set_id="SET-1")
        rec2 = recommendation(set_id="SET-1")
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [rec1, rec2]}
        )
        self.assertEqual(result["record_counts"]["pair_specific_records"], 2)
        self.assertEqual(result["record_counts"]["independent_source_locators"], 1)

    def test_different_source_families_are_reported(self):
        dailymed = {
            "evidence_attribution": {
                "clinical_pk_evidence": {"evidence": [{
                    "category": "pair_specific_clinical_pk",
                    "perpetrator_drug": "drug-a",
                    "affected_drug": "drug-b",
                    "source_provenance": {"source": "DailyMed", "set_id": "D1",
                                          "effective_date": "2026-01-01"},
                }]}
            }
        }
        result = assess_clinical_ddi_evidence_support(
            identity(), dailymed,
            {"avoid_concomitant_use": [recommendation(source="openFDA", set_id="F1")]}
        )
        self.assertEqual(result["source_families"], ["DailyMed", "openFDA"])
        self.assertEqual(result["dimensions"]["source_diversity"], "multiple_source_families")

    def test_explicit_avoid_vs_permissive_statements_flag_unresolved_disagreement(self):
        avoid = recommendation(text="Avoid concomitant use of drug-a with drug-b.")
        permissive = recommendation(
            kind="monitoring",
            text="Drug-a and drug-b may be coadministered.",
            set_id="SET-2",
        )
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [avoid], "monitoring": [permissive]}
        )
        self.assertEqual(result["evidence_support"], "limited")
        self.assertEqual(
            result["source_disagreements"][0]["resolution"], "unresolved"
        )

    def test_non_conflicting_statements_do_not_raise_disagreement(self):
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {
                "avoid_concomitant_use": [recommendation()],
                "monitoring": [recommendation(
                    kind="monitoring",
                    text="Monitor the patient for QT prolongation.",
                    set_id="SET-2",
                )],
            }
        )
        self.assertEqual(result["source_disagreements"], [])

    def test_source_missing_provenance_is_counted_as_incomplete(self):
        rec = recommendation()
        rec["evidence"]["source_provenance"] = {"source": "openFDA"}
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [rec]}
        )
        self.assertEqual(result["evidence_support"], "limited")
        self.assertEqual(result["record_counts"]["pair_specific_records_with_complete_provenance"], 0)

    def test_non_dict_inputs_fail_safely(self):
        result = assess_clinical_ddi_evidence_support("bad", [], [])
        self.assertEqual(result["status"], "assessed")
        self.assertEqual(result["evidence_support"], "insufficient")

    def test_raw_partner_record_without_pair_marker_is_not_promoted(self):
        dailymed = {
            "partner_evidence": {
                "perpetrator": {
                    "individual_interactions": [{
                        "statement": "Drug-b is a CYP inhibitor.",
                        "source": "DailyMed",
                    }]
                }
            }
        }
        result = assess_clinical_ddi_evidence_support(identity(), dailymed, {})
        self.assertEqual(result["evidence_support"], "insufficient")

    def test_evidence_support_is_not_a_numeric_probability_or_severity(self):
        result = assess_clinical_ddi_evidence_support(
            identity(), {}, {"avoid_concomitant_use": [recommendation()]}
        )
        self.assertNotIn("probability", result)
        self.assertNotIn("severity_score", result)
        self.assertIn("not a probability", result["scope_limit"])


if __name__ == "__main__":
    unittest.main()
