import json
import unittest

from engine.clinical_ddi_evidence_reconciliation import reconcile_clinical_ddi_evidence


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


def rec(text, kind="avoid_concomitant_use", source="openFDA", locator="F-1",
        effective="20260101", version="2", **scope):
    return {
        "evidence": {
            "recommendation_type": kind,
            "recommendation": text,
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
            "section": scope.get("section", "Drug Interactions"),
            "dose_context": scope.get("dose_context"),
            "route": scope.get("route"),
            "formulation": scope.get("formulation"),
            "population": scope.get("population"),
            "source_provenance": {
                "source": source, "set_id": locator,
                "effective_time": effective, "version": version,
                "section": scope.get("section", "Drug Interactions"),
            },
        }
    }


class TestClinicalDDIEvidenceReconciliation(unittest.TestCase):
    def run_reconcile(self, dailymed=None, recommendations=None, ident=None):
        return reconcile_clinical_ddi_evidence(
            ident if ident is not None else identity(), dailymed or {}, recommendations or {}
        )

    def test_identity_conflict_blocks_reconciliation(self):
        result = self.run_reconcile(ident=identity("mismatch", False, "identity_conflict"))
        self.assertEqual(result["status"], "blocked_by_identity_gate")
        self.assertEqual(result["record_count"], 0)

    def test_missing_identity_blocks_reconciliation(self):
        result = reconcile_clinical_ddi_evidence(None, {}, {})
        self.assertEqual(result["identity_status"], "not_assessed")

    def test_ineligible_identity_blocks_reconciliation(self):
        result = self.run_reconcile(ident=identity(eligible=False))
        self.assertEqual(result["status"], "blocked_by_identity_gate")

    def test_inconclusive_identity_is_disclosed(self):
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [rec("Avoid concomitant use.")]},
                                    ident=identity("inconclusive"))
        self.assertEqual(result["status"], "identity_inconclusive")
        self.assertTrue(result["scope_review_required"])

    def test_openfda_pair_recommendation_is_collected(self):
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [rec("Avoid concomitant use.")]})
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["records"][0]["source"], "openFDA")
        self.assertEqual(result["status"], "single_source_evidence_reviewed")

    def test_pair_specific_dailymed_pk_is_collected(self):
        pk = {"category": "pair_specific_clinical_pk", "source_provenance": {
            "source": "DailyMed", "set_id": "D-1", "effective_date": "2026-02-03"},
            "value": "2.1", "unit": "ratio"}
        result = self.run_reconcile(dailymed={"evidence_attribution": {
            "clinical_pk_evidence": {"evidence": [pk]}}})
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["records"][0]["semantic_kind"], "pair_specific_pk_measurement")

    def test_unattributed_dailymed_cyp_context_is_not_promoted(self):
        result = self.run_reconcile(dailymed={"partner_evidence": {"perpetrator": {
            "individual_interactions": [{"statement": "Drug B is a CYP inhibitor."}]}}})
        self.assertEqual(result["record_count"], 0)
        self.assertEqual(result["status"], "no_pair_specific_evidence")

    def test_exact_text_duplicates_are_grouped_but_retained(self):
        text = "Avoid concomitant use of drug A and drug B."
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [
            rec(text, locator="F-1"), rec(text, locator="F-2", version="3")
        ]})
        self.assertEqual(result["record_count"], 2)
        self.assertEqual(len(result["duplicate_groups"]), 1)
        self.assertEqual(result["duplicate_groups"][0]["independent_confirmation_count"], 1)

    def test_duplicate_group_across_source_families_is_not_independent_confirmation(self):
        text = "Avoid concomitant use of drug A and drug B."
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [
            rec(text, source="openFDA", locator="F-1"),
            rec(text, source="DailyMed", locator="D-1"),
        ]})
        group = result["duplicate_groups"][0]
        self.assertEqual(group["source_families"], ["DailyMed", "openFDA"])
        self.assertEqual(group["independent_confirmation_count"], 1)
        self.assertEqual(result["status"], "multi_source_evidence_reconciled_with_limits")

    def test_explicit_avoid_and_permissive_statement_is_unresolved_conflict(self):
        result = self.run_reconcile(recommendations={
            "avoid_concomitant_use": [rec("Avoid concomitant use of drug A and drug B.")],
            "monitoring": [rec("Drug A and drug B may be coadministered.", "monitoring", locator="F-2")],
        })
        self.assertEqual(result["status"], "unresolved_disagreement")
        self.assertEqual(result["disagreements"][0]["resolution"], "unresolved")

    def test_same_label_avoid_and_permissive_is_flagged_separately(self):
        result = self.run_reconcile(recommendations={
            "avoid_concomitant_use": [rec("Avoid concomitant use.", locator="F-SAME")],
            "monitoring": [rec("May be coadministered.", "monitoring", locator="F-SAME")],
        })
        self.assertEqual(result["disagreements"][0]["classification"], "same_label_conflict")

    def test_scope_mismatch_is_explicitly_flagged_in_conflict_comparison(self):
        result = self.run_reconcile(recommendations={
            "avoid_concomitant_use": [rec("Avoid concomitant use.", locator="F-1", route="oral")],
            "monitoring": [rec("May be coadministered.", "monitoring", locator="F-2", route="intravenous")],
        })
        disagreement = result["disagreements"][0]
        self.assertEqual(disagreement["classification"], "scope_mismatch_requires_context_review")
        self.assertEqual(disagreement["pair_comparisons"][0]["scope_comparison"]["different_dimensions"], ["route"])

    def test_conflicting_versions_report_temporal_difference(self):
        result = self.run_reconcile(recommendations={
            "avoid_concomitant_use": [rec("Avoid concomitant use.", locator="F-1", effective="20240101")],
            "monitoring": [rec("May be coadministered.", "monitoring", locator="F-2", effective="20260101")],
        })
        self.assertEqual(result["disagreements"][0]["pair_comparisons"][0]["temporal_relation"], "different_effective_dates")

    def test_monitoring_and_dose_adjustment_are_not_direct_contradictions(self):
        result = self.run_reconcile(recommendations={
            "dose_adjustment": [rec("Dose adjustment may be necessary.", "dose_adjustment")],
            "monitoring": [rec("Monitor clinical response.", "monitoring", locator="F-2")],
        })
        self.assertEqual(result["disagreements"], [])
        self.assertEqual(result["management_divergence"], [])

    def test_avoid_plus_monitoring_is_management_divergence_not_direct_conflict(self):
        result = self.run_reconcile(recommendations={
            "avoid_concomitant_use": [rec("Avoid concomitant use.")],
            "monitoring": [rec("Monitor for toxicity.", "monitoring", locator="F-2")],
        })
        self.assertEqual(result["disagreements"], [])
        self.assertEqual(result["management_divergence"][0]["classification"], "not_automatically_a_contradiction")

    def test_label_effective_dates_are_sorted_chronologically(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", locator="F-2", effective="20260305"),
            rec("Monitor toxicity.", "monitoring", locator="F-1", effective="20250101"),
        ]})
        self.assertEqual([x["effective_date"] for x in result["chronology"]], ["2025-01-01", "2026-03-05"])
        self.assertTrue(result["chronology_has_multiple_dates"])

    def test_iso_effective_date_is_normalized(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", effective="2026-04-02")
        ]})
        self.assertEqual(result["chronology"][0]["effective_date"], "2026-04-02")

    def test_invalid_effective_date_is_preserved_not_crashing(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", effective="20269999")
        ]})
        self.assertEqual(result["chronology"][0]["effective_date"], "20269999")

    def test_version_metadata_is_preserved(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", version="label-v7")
        ]})
        self.assertEqual(result["records"][0]["version"], "label-v7")

    def test_source_locator_is_preserved(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", locator="SPL-ABC")
        ]})
        self.assertEqual(result["records"][0]["source_locator"], "SPL-ABC")

    def test_scope_context_is_preserved(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", route="oral", formulation="tablet",
                population="adult", dose_context="10 mg")
        ]})
        scope = result["records"][0]["scope"]
        self.assertEqual(scope["route"], "oral")
        self.assertEqual(scope["formulation"], "tablet")
        self.assertEqual(scope["population"], "adult")
        self.assertEqual(scope["dose_context"], "10 mg")

    def test_unknown_statement_is_kept_as_unclassified_pair_evidence(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("An interaction was observed.", "pair_specific_recommendation")
        ]})
        self.assertEqual(result["records"][0]["semantic_kind"], "informational_or_unclassified")

    def test_source_family_names_are_reported(self):
        result = self.run_reconcile(recommendations={"monitoring": [
            rec("Monitor response.", "monitoring", source="openFDA"),
            rec("Monitor toxicity.", "monitoring", source="DailyMed", locator="D-2"),
        ]})
        self.assertEqual(result["source_families"], ["DailyMed", "openFDA"])

    def test_pair_specific_records_are_not_dropped_when_provenance_is_missing(self):
        item = {"category": "pair_specific_clinical_pk", "value": "1.5"}
        result = self.run_reconcile(dailymed={"clinical_pk_evidence": {"records": [item]}})
        self.assertEqual(result["record_count"], 1)
        self.assertIsNone(result["records"][0]["source_locator"])

    def test_raw_source_record_is_retained_for_audit(self):
        item = rec("Monitor response.", "monitoring")
        result = self.run_reconcile(recommendations={"monitoring": [item]})
        self.assertEqual(result["records"][0]["original_record"], item)

    def test_json_serialization_succeeds_for_normalized_reconciliation(self):
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [rec("Avoid concomitant use.")]})
        encoded = json.dumps(result)
        self.assertIn("avoid_or_contraindicated", encoded)

    def test_no_source_records_returns_clear_empty_status(self):
        result = self.run_reconcile()
        self.assertEqual(result["status"], "no_pair_specific_evidence")
        self.assertEqual(result["record_count"], 0)

    def test_duplicate_statements_are_normalized_case_and_punctuation_insensitive(self):
        result = self.run_reconcile(recommendations={"avoid_concomitant_use": [
            rec("AVOID concomitant use of drug A!"),
            rec("Avoid concomitant use of drug A", locator="F-2"),
        ]})
        self.assertEqual(len(result["duplicate_groups"]), 1)

    def test_non_dict_inputs_fail_safely(self):
        result = reconcile_clinical_ddi_evidence("bad", [], [])
        self.assertEqual(result["status"], "blocked_by_identity_gate")


if __name__ == "__main__":
    unittest.main()
