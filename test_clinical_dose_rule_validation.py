import unittest
from engine.clinical_dose_rule_validation import (
    DoseRuleValidationError, validate_dose_rule, calculate_dose_preview,
)

class TestDoseRuleValidation(unittest.TestCase):
    def rule(self, **updates):
        rule = {
            "rule_id": "rule-1", "evidence_ids": ["dose-evidence-1"],
            "source_verified": True, "clinician_approved": True,
            "indication": "approved indication", "route": "oral",
            "dosage_form": "tablet", "strength": "10 mg tablet",
            "dose_basis": "mg_per_kg", "dose_value": 2,
            "dose_unit": "mg", "frequency_per_day": 2,
            "max_single_dose": 100, "max_daily_dose": 150,
            "weight_min_kg": 5, "weight_max_kg": 60,
            "allowed_renal_statuses": ["normal", "mild"],
            "allowed_hepatic_classes": ["A", "unknown"],
        }
        rule.update(updates)
        return rule
    def inputs(self, **updates):
        data = {"indication": "approved indication", "route": "oral", "dosage_form": "tablet", "age_years": 30, "weight_kg": 20, "renal_status": "normal", "hepatic_class": "A"}
        data.update(updates)
        return data
    def test_valid_rule_normalizes_and_fingerprints(self):
        result = validate_dose_rule(self.rule())
        self.assertEqual(result["status"], "valid_structured_rule")
        self.assertEqual(len(result["rule_fingerprint"]), 64)
    def test_weight_based_arithmetic_is_traceable(self):
        result = calculate_dose_preview(self.rule(), self.inputs())
        self.assertEqual(result["calculation"]["single_dose"], 40)
        self.assertEqual(result["calculation"]["daily_amount"], 80)
        self.assertEqual(result["status"], "calculation_preview_only")
        self.assertEqual(result["evidence_ids"], ["dose-evidence-1"])
    def test_fixed_dose(self):
        rule = self.rule(dose_basis="fixed", dose_value=10, max_single_dose=10, max_daily_dose=20)
        result = calculate_dose_preview(rule, self.inputs())
        self.assertEqual(result["calculation"]["single_dose"], 10)
    def test_body_surface_area_dose(self):
        rule = self.rule(dose_basis="mg_per_m2", dose_value=5, max_single_dose=20, max_daily_dose=20, frequency_per_day=1)
        result = calculate_dose_preview(rule, self.inputs(body_surface_area_m2=1.5))
        self.assertEqual(result["calculation"]["single_dose"], 7.5)
    def test_requires_source_verification(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(source_verified=False))
    def test_requires_clinician_approval(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(clinician_approved=False))
    def test_unknown_rule_fields_rejected(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(patient_name="x"))
    def test_missing_evidence_rejected(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(evidence_ids=[]))
    def test_duplicate_evidence_rejected(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(evidence_ids=["x", "x"]))
    def test_non_mg_units_not_converted(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(dose_unit="mL"))
    def test_bool_is_not_numeric(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(dose_value=True))
    def test_nonfinite_values_rejected(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(dose_value=float("nan")))
    def test_invalid_maximum_relationship(self):
        with self.assertRaises(DoseRuleValidationError): validate_dose_rule(self.rule(max_daily_dose=10))
    def test_age_outside_rule_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(age_max_years=17), self.inputs())
    def test_weight_outside_rule_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(weight_kg=80))
    def test_missing_weight_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs().copy() | {"weight_kg": None})
    def test_indication_mismatch_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(indication="other"))
    def test_route_mismatch_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(route="intravenous"))
    def test_formulation_mismatch_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(dosage_form="suspension"))
    def test_renal_scope_mismatch_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(renal_status="severe"))
    def test_hepatic_scope_mismatch_blocked(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(hepatic_class="C"))
    def test_max_single_dose_exceedance_blocks_not_caps(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(max_single_dose=30), self.inputs())
    def test_max_daily_dose_exceedance_blocks(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(max_daily_dose=70), self.inputs())
    def test_bsa_required_for_bsa_rule(self):
        rule = self.rule(dose_basis="mg_per_m2", dose_value=5, max_single_dose=100, max_daily_dose=100)
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(rule, self.inputs())
    def test_unknown_patient_input_rejected(self):
        with self.assertRaises(DoseRuleValidationError): calculate_dose_preview(self.rule(), self.inputs(patient_id="123"))
    def test_preview_is_not_prescription_and_not_persisted(self):
        result = calculate_dose_preview(self.rule(), self.inputs())
        self.assertTrue(result["requires_independent_clinician_review"])
        self.assertEqual(result["persistence"], "not_persisted")
        self.assertIn("not a prescription", result["limitations"][0])
    def test_drug_record_exposes_additive_rule_validation_contract(self):
        from database.drug_record import DrugRecord
        record = DrugRecord().to_dict()
        contract = record["safety"]["clinical_dose_rule_validation"]
        self.assertEqual(contract["status"], "not_assessed")
        self.assertEqual(contract["calculation_status"], "not_calculated")

if __name__ == "__main__": unittest.main()
