import json
import unittest

from engine.patient_context_intelligence import (
    PatientContextValidationError,
    build_patient_context_intelligence,
)


def profile_with(*records, special_populations=None):
    return {
        "safety": {
            "clinical_safety_intelligence": {
                "status": "available" if records else "not_assessed",
                "records": list(records),
            }
        },
        "special_populations": special_populations or {},
    }


def matched_ddi_identity():
    return {
        "perpetrator": {
            "ddi_identity_eligible": True,
            "molecular_identity": {"status": "matched"},
        },
        "affected": {
            "ddi_identity_eligible": True,
            "molecular_identity": {"status": "matched"},
        },
    }


def evidence(domain, text, source="DailyMed", set_id="set-1", route="ORAL"):
    return {
        "domain": domain,
        "source": source,
        "section": domain,
        "text": text,
        "provenance": {
            "label_set_id": set_id,
            "label_version": "4",
            "effective_date": "20260101",
        },
        "scope": {"route": route, "brand_name": "Example"},
    }


class TestPatientContextIntelligence(unittest.TestCase):
    def test_empty_context_is_not_assessed(self):
        result = build_patient_context_intelligence(profile_with(), {})
        self.assertEqual(result["status"], "no_context_factors_supplied")

    def test_missing_profile_is_handled_without_exception(self):
        result = build_patient_context_intelligence(None, {"age_years": 40})
        self.assertEqual(result["status"], "context_supplied_no_specific_label_domain_triggered")

    def test_pediatric_age_surfaces_pediatric_evidence(self):
        record = evidence("pediatric", "Safety in pediatric patients is not established.")
        result = build_patient_context_intelligence(profile_with(record), {"age_years": 12})
        self.assertEqual(result["context_summary"]["age_group"], "pediatric")
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["matched_evidence"][0]["domain"], "pediatric")

    def test_age_zero_is_accepted_as_pediatric(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 0})
        self.assertEqual(result["context_summary"]["age_group"], "pediatric")

    def test_age_below_eighteen_is_pediatric(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 17.99})
        self.assertEqual(result["context_summary"]["age_group"], "pediatric")

    def test_age_eighteen_is_adult(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 18})
        self.assertEqual(result["context_summary"]["age_group"], "adult")
        self.assertEqual(result["status"], "context_supplied_no_specific_label_domain_triggered")

    def test_age_sixty_four_is_adult(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 64})
        self.assertEqual(result["context_summary"]["age_group"], "adult")

    def test_age_sixty_five_surfaces_geriatric_evidence(self):
        record = evidence("geriatric", "Dose selection in geriatric patients requires caution.")
        result = build_patient_context_intelligence(profile_with(record), {"age_years": 65})
        self.assertEqual(result["context_summary"]["age_group"], "geriatric")
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_age_one_hundred_twenty_is_accepted(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 120})
        self.assertEqual(result["context_summary"]["age_group"], "geriatric")

    def test_age_above_maximum_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"age_years": 121})

    def test_negative_age_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"age_years": -1})

    def test_boolean_age_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"age_years": True})

    def test_non_numeric_age_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"age_years": "65"})

    def test_pregnancy_context_surfaces_pregnancy_evidence(self):
        record = evidence("pregnancy", "There are limited data in pregnant patients.")
        result = build_patient_context_intelligence(
            profile_with(record), {"pregnancy_status": "pregnant", "pregnancy_trimester": 2}
        )
        self.assertEqual(result["context_summary"]["pregnancy_context"], "pregnant")
        self.assertEqual(result["context_summary"]["pregnancy_trimester"], 2)
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_pregnancy_lactation_combined_evidence_is_surfaced_for_pregnancy(self):
        record = evidence("pregnancy_lactation_combined", "Pregnancy and breastfeeding information.")
        result = build_patient_context_intelligence(
            profile_with(record), {"pregnancy_status": "pregnant"}
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_not_pregnant_does_not_surface_pregnancy_records(self):
        record = evidence("pregnancy", "Pregnancy label text.")
        result = build_patient_context_intelligence(
            profile_with(record), {"pregnancy_status": "not_pregnant"}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_unknown_pregnancy_status_does_not_surface_pregnancy_records(self):
        record = evidence("pregnancy", "Pregnancy label text.")
        result = build_patient_context_intelligence(
            profile_with(record), {"pregnancy_status": "unknown"}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_invalid_pregnancy_status_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"pregnancy_status": "maybe"})

    def test_trimester_without_pregnancy_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"pregnancy_status": "unknown", "pregnancy_trimester": 1}
            )

    def test_invalid_trimester_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"pregnancy_status": "pregnant", "pregnancy_trimester": 4}
            )

    def test_lactation_context_surfaces_lactation_evidence(self):
        record = evidence("lactation", "Consider exposure during breastfeeding.")
        result = build_patient_context_intelligence(
            profile_with(record), {"lactation_status": "breastfeeding"}
        )
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["context_summary"]["lactation_context"], "breastfeeding")

    def test_combined_pregnancy_lactation_record_is_surfaced_for_lactation(self):
        record = evidence("pregnancy_lactation_combined", "Pregnancy or lactation statement.")
        result = build_patient_context_intelligence(
            profile_with(record), {"lactation_status": "breastfeeding"}
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_not_breastfeeding_does_not_surface_lactation_record(self):
        record = evidence("lactation", "Lactation label text.")
        result = build_patient_context_intelligence(
            profile_with(record), {"lactation_status": "not_breastfeeding"}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_invalid_lactation_status_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"lactation_status": "yes"})

    def test_renal_impairment_surfaces_renal_evidence(self):
        record = evidence("renal", "Use caution in renal impairment.")
        result = build_patient_context_intelligence(
            profile_with(record),
            {"renal_function": {"impairment_status": "moderate", "egfr_ml_min_1_73m2": 42}},
        )
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["context_summary"]["renal_function_provided"], True)

    def test_renal_creatinine_clearance_measurement_surfaces_renal_evidence(self):
        record = evidence("renal", "Renal function may affect exposure.")
        result = build_patient_context_intelligence(
            profile_with(record),
            {"renal_function": {"creatinine_clearance_ml_min": 48}},
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_normal_renal_status_without_measurement_does_not_trigger_renal_match(self):
        record = evidence("renal", "Renal label text.")
        result = build_patient_context_intelligence(
            profile_with(record), {"renal_function": {"impairment_status": "normal"}}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_renal_values_are_not_converted_to_ckd_stage(self):
        result = build_patient_context_intelligence(
            profile_with(), {"renal_function": {"egfr_ml_min_1_73m2": 28}}
        )
        self.assertNotIn("ckd_stage", result["context_summary"])
        self.assertTrue(result["interpretation_policy"]["no_diagnosis_or_risk_score_is_generated"])

    def test_invalid_egfr_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"renal_function": {"egfr_ml_min_1_73m2": 300}}
            )

    def test_boolean_egfr_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"renal_function": {"egfr_ml_min_1_73m2": True}}
            )

    def test_unsupported_renal_nested_field_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"renal_function": {"dialysis": True}}
            )

    def test_hepatic_impairment_surfaces_hepatic_evidence(self):
        record = evidence("hepatic", "Patients with hepatic impairment require review.")
        result = build_patient_context_intelligence(
            profile_with(record),
            {"hepatic_function": {"impairment_status": "moderate", "child_pugh_class": "B"}},
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_child_pugh_class_c_surfaces_hepatic_evidence(self):
        record = evidence("hepatic", "Hepatic impairment information.")
        result = build_patient_context_intelligence(
            profile_with(record), {"hepatic_function": {"child_pugh_class": "C"}}
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_invalid_child_pugh_class_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"hepatic_function": {"child_pugh_class": "D"}}
            )

    def test_normal_hepatic_status_without_class_does_not_trigger_match(self):
        record = evidence("hepatic", "Hepatic label text.")
        result = build_patient_context_intelligence(
            profile_with(record), {"hepatic_function": {"impairment_status": "normal"}}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_comorbidity_phrase_candidate_is_surfaced(self):
        record = evidence("warnings_and_precautions", "Use caution in patients with heart failure.")
        result = build_patient_context_intelligence(
            profile_with(record), {"comorbidities": ["heart failure"]}
        )
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["matched_evidence"][0]["match_type"], "lexical_candidate")
        self.assertFalse(result["matched_evidence"][0]["clinical_relevance_established"])

    def test_comorbidity_matching_is_case_insensitive(self):
        record = evidence("warnings_and_precautions", "Patients with DIABETES require monitoring.")
        result = build_patient_context_intelligence(
            profile_with(record), {"comorbidities": ["diabetes"]}
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_comorbidity_matching_uses_phrase_boundaries(self):
        record = evidence("warnings_and_precautions", "No data for diabetic neuropathy.")
        result = build_patient_context_intelligence(
            profile_with(record), {"comorbidities": ["diabetes"]}
        )
        self.assertEqual(result["matched_evidence_count"], 0)

    def test_unmatched_comorbidity_is_not_claimed_as_absent_risk(self):
        result = build_patient_context_intelligence(
            profile_with(), {"comorbidities": ["rare condition"]}
        )
        self.assertEqual(result["status"], "context_supplied_no_matching_label_evidence")
        self.assertEqual(
            result["unmatched_context_factors"][0]["status"],
            "no_matching_label_evidence_found",
        )

    def test_legacy_special_population_field_is_surfaced_with_provenance_caveat(self):
        result = build_patient_context_intelligence(
            profile_with(special_populations={"renal": "Legacy renal text."}),
            {"renal_function": {"impairment_status": "severe"}},
        )
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["matched_evidence"][0]["source"], "legacy_profile_field")
        self.assertEqual(
            result["matched_evidence"][0]["provenance"]["status"],
            "not_attached_to_legacy_field",
        )

    def test_provenance_and_product_scope_are_preserved(self):
        record = evidence("renal", "Renal statement.", set_id="stable-set", route="TOPICAL")
        result = build_patient_context_intelligence(
            profile_with(record), {"renal_function": {"impairment_status": "mild"}}
        )
        item = result["matched_evidence"][0]
        self.assertEqual(item["provenance"]["label_set_id"], "stable-set")
        self.assertEqual(item["scope"]["route"], "TOPICAL")

    def test_same_record_matching_multiple_factors_is_returned_once(self):
        record = evidence("pregnancy_lactation_combined", "Combined pregnancy and lactation section.")
        result = build_patient_context_intelligence(
            profile_with(record),
            {"pregnancy_status": "pregnant", "lactation_status": "breastfeeding"},
        )
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(
            set(result["matched_evidence"][0]["matched_context_factors"]),
            {"pregnancy", "lactation"},
        )

    def test_different_sources_are_not_collapsed(self):
        a = evidence("renal", "Same wording.", source="DailyMed", set_id="spl-a")
        b = evidence("renal", "Same wording.", source="openFDA", set_id="spl-a")
        result = build_patient_context_intelligence(
            profile_with(a, b), {"renal_function": {"impairment_status": "mild"}}
        )
        self.assertEqual(result["matched_evidence_count"], 2)

    def test_missing_label_evidence_is_not_called_safe(self):
        result = build_patient_context_intelligence(
            profile_with(), {"renal_function": {"impairment_status": "severe"}}
        )
        self.assertNotIn("safe", result["status"].lower())
        self.assertTrue(result["interpretation_policy"]["missing_label_evidence_is_not_evidence_of_safety"])

    def test_no_dose_or_severity_is_generated(self):
        result = build_patient_context_intelligence(
            profile_with(), {"renal_function": {"impairment_status": "severe"}}
        )
        self.assertTrue(result["interpretation_policy"]["no_dose_or_regimen_is_calculated"])
        self.assertTrue(result["interpretation_policy"]["no_severity_or_probability_is_inferred"])
        self.assertNotIn("recommended_dose", result)

    def test_patient_context_is_marked_not_persisted(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 70})
        self.assertTrue(result["interpretation_policy"]["patient_context_is_not_persisted"])

    def test_patient_identifier_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"patient_id": "123", "age_years": 40})

    def test_name_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"name": "Patient", "age_years": 40})

    def test_unknown_context_key_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"weight_kg": 70})

    def test_non_object_context_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), ["age_years", 40])

    def test_non_list_comorbidities_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"comorbidities": "diabetes"})

    def test_too_many_comorbidities_are_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"comorbidities": [f"condition-{i}" for i in range(31)]}
            )

    def test_empty_comorbidity_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"comorbidities": [" "]})

    def test_oversized_comorbidity_is_rejected(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"comorbidities": ["x" * 101]})

    def test_renal_assessment_date_format_is_validated(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(
                profile_with(), {"renal_function": {"assessment_date": "01-01-2026"}}
            )

    def test_result_is_json_serializable(self):
        record = evidence("pediatric", "Pediatric text.")
        result = build_patient_context_intelligence(profile_with(record), {"age_years": 4})
        json.dumps(result)

    def test_multiple_context_domains_are_returned_together(self):
        records = (
            evidence("pediatric", "Pediatric label text."),
            evidence("renal", "Renal label text."),
            evidence("hepatic", "Hepatic label text."),
        )
        result = build_patient_context_intelligence(
            profile_with(*records),
            {
                "age_years": 10,
                "renal_function": {"impairment_status": "moderate"},
                "hepatic_function": {"impairment_status": "mild"},
            },
        )
        self.assertEqual(result["matched_evidence_count"], 3)
        self.assertEqual(
            set(result["domain_assessments"]),
            {"age", "renal_function", "hepatic_function"},
        )

    def test_domain_without_matching_records_is_explicit(self):
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 10}
        )
        self.assertEqual(
            result["domain_assessments"]["age"]["status"],
            "no_matching_label_evidence_found",
        )

    def test_result_does_not_echo_patient_identifiers(self):
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 40, "comorbidities": ["diabetes"]}
        )
        encoded = json.dumps(result)
        self.assertNotIn("sensitive-id", encoded)
        self.assertNotIn("date_of_birth", encoded)

    def test_source_label_scope_is_not_reinterpreted(self):
        record = evidence("renal", "Renal statement.", route="INTRAVENOUS")
        result = build_patient_context_intelligence(
            profile_with(record), {"renal_function": {"impairment_status": "moderate"}}
        )
        self.assertEqual(result["matched_evidence"][0]["scope"]["route"], "INTRAVENOUS")


    def test_exact_duplicate_source_record_is_deduplicated(self):
        record = evidence("renal", "Same renal text.", source="DailyMed", set_id="same-set")
        result = build_patient_context_intelligence(
            profile_with(record, dict(record)),
            {"renal_function": {"impairment_status": "mild"}},
        )
        self.assertEqual(result["matched_evidence_count"], 1)

    def test_different_label_versions_remain_distinct(self):
        first = evidence("renal", "Same renal text.", set_id="same-set")
        second = evidence("renal", "Same renal text.", set_id="same-set")
        second["provenance"]["label_version"] = "5"
        result = build_patient_context_intelligence(
            profile_with(first, second),
            {"renal_function": {"impairment_status": "mild"}},
        )
        self.assertEqual(result["matched_evidence_count"], 2)

    def test_multiple_comorbidities_are_assessed_together(self):
        first = evidence("warnings_and_precautions", "Use caution in diabetes.")
        second = evidence("contraindications", "Avoid in patients with heart failure.")
        result = build_patient_context_intelligence(
            profile_with(first, second),
            {"comorbidities": ["hypertension", "diabetes", "heart failure"]},
        )
        self.assertEqual(result["domain_assessments"]["comorbidity"]["status"], "evidence_candidates_found")
        self.assertEqual(result["domain_assessments"]["comorbidity"]["contexts"], [
            "hypertension", "diabetes", "heart failure"
        ])
        self.assertEqual(result["matched_evidence_count"], 2)

    def test_nested_renal_object_must_be_an_object(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"renal_function": "impaired"})

    def test_list_valued_status_is_rejected_cleanly(self):
        with self.assertRaises(PatientContextValidationError):
            build_patient_context_intelligence(profile_with(), {"pregnancy_status": ["pregnant"]})


    def test_verified_ddi_pair_surfaces_geriatric_population_evidence(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA",
                    "source_locator": "SPL-PAIR",
                    "effective_date": "20260101",
                    "version": "2",
                    "statement": "Use caution in elderly patients.",
                    "scope": {"population": "elderly patients"},
                    "original_record": {"evidence": {"recommendation": "Use caution in elderly patients."}},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 70}, ddi_assessment=ddi
        )
        self.assertEqual(
            result["ddi_context_assessment"]["status"],
            "verified_pair_evidence_available",
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 1)

    def test_verified_ddi_pair_surfaces_pregnancy_statement(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "DailyMed", "statement": "Use during pregnancy has not been studied.",
                    "scope": {}, "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"pregnancy_status": "pregnant"}, ddi_assessment=ddi
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 1)

    def test_verified_ddi_pair_surfaces_renal_statement(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA", "statement": "Monitor renal function during treatment.",
                    "scope": {}, "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(),
            {"renal_function": {"impairment_status": "moderate"}},
            ddi_assessment=ddi,
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 1)

    def test_verified_ddi_pair_surfaces_exact_comorbidity_phrase(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA", "statement": "Patients with heart failure require review.",
                    "scope": {}, "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"comorbidities": ["heart failure"]}, ddi_assessment=ddi
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 1)

    def test_unverified_ddi_pair_is_blocked(self):
        ddi = {
            "structural_identity_verified": False,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{"statement": "Elderly patients."}],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 70}, ddi_assessment=ddi
        )
        self.assertEqual(
            result["ddi_context_assessment"]["status"], "blocked_by_identity_gate"
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 0)

    def test_inconclusive_ddi_pair_is_blocked(self):
        ddi = {
            "structural_identity_verified": False,
            "clinical_evidence_reconciliation": {
                "identity_status": "inconclusive",
                "records": [{"statement": "Elderly patients."}],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 70}, ddi_assessment=ddi
        )
        self.assertEqual(
            result["ddi_context_assessment"]["status"], "blocked_by_identity_gate"
        )

    def test_ddi_assessment_absence_is_disclosed(self):
        result = build_patient_context_intelligence(profile_with(), {"age_years": 70})
        self.assertEqual(result["ddi_context_assessment"]["status"], "not_supplied")

    def test_verified_ddi_record_without_context_language_is_not_matched(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA", "statement": "Avoid concomitant use.",
                    "scope": {}, "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 70}, ddi_assessment=ddi
        )
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 0)

    def test_ddi_provenance_and_scope_are_preserved(self):
        ddi = {
            "identity_resolution": matched_ddi_identity(),
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "DailyMed", "source_locator": "D-PAIR",
                    "effective_date": "20260201", "version": "7",
                    "statement": "Use caution in renal impairment.",
                    "scope": {"population": "renal impairment", "route": "ORAL"},
                    "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(),
            {"renal_function": {"impairment_status": "mild"}},
            ddi_assessment=ddi,
        )
        item = result["ddi_context_assessment"]["matched_evidence"][0]
        self.assertEqual(item["provenance"]["source_locator"], "D-PAIR")
        self.assertEqual(item["scope"]["route"], "ORAL")


    def test_ddi_verification_flags_without_identity_records_are_not_trusted(self):
        ddi = {
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA", "statement": "Use caution in elderly patients.",
                    "scope": {}, "original_record": {},
                }],
            },
        }
        result = build_patient_context_intelligence(
            profile_with(), {"age_years": 70}, ddi_assessment=ddi
        )
        self.assertEqual(result["ddi_context_assessment"]["status"], "blocked_by_identity_gate")
        self.assertEqual(result["ddi_context_assessment"]["matched_evidence_count"], 0)

    def test_unknown_domain_records_are_not_matched(self):
        record = evidence("unknown_domain", "Unclassified statement.")
        result = build_patient_context_intelligence(
            profile_with(record), {"pregnancy_status": "pregnant"}
        )
        self.assertEqual(result["matched_evidence_count"], 0)


if __name__ == "__main__":
    unittest.main()
