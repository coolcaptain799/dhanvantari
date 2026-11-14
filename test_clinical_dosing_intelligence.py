import unittest

from database.drug_record import DrugRecord
from engine.clinical_dosing_intelligence import (
    assess_patient_dosing_context,
    build_clinical_dosing_intelligence,
)


class TestClinicalDosingIntelligence(unittest.TestCase):
    def dailymed(self, sections):
        return {"status": "success", "selected_setid": "set-1", "selected_title": "Example 10 mg tablet", "label_metadata": {"spl_version": "4", "effective_date": "20260101"}, "sections": sections}

    def test_extracts_dosage_and_administration(self):
        result = build_clinical_dosing_intelligence(self.dailymed([
            {"title": "2 Dosage and Administration", "text": "Adults: take 10 mg once daily."}
        ]), {})
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["records"][0]["domain"], "dosage_and_administration")
        self.assertEqual(result["records"][0]["extracted_features"]["dose_quantity_tokens"], ["10 mg"])
        self.assertTrue(result["records"][0]["extracted_features"]["frequency_language_present"])

    def test_extracts_formulation_and_route(self):
        result = build_clinical_dosing_intelligence(self.dailymed([
            {"title": "Dosage Forms and Strengths", "text": "10 mg oral tablet."}
        ]), {})
        item = result["records"][0]
        self.assertEqual(item["domain"], "dosage_forms_and_strengths")
        self.assertIn("oral", item["extracted_features"]["routes_mentioned"])

    def test_extracts_population_domains(self):
        sections = [
            {"title": "Pediatric Use", "text": "Pediatric dosing has not been established."},
            {"title": "Geriatric Use", "text": "No dosage adjustment is required."},
            {"title": "Pregnancy", "text": "Use only if clearly needed."},
            {"title": "Lactation", "text": "Consider benefits and risks."},
            {"title": "Renal Impairment", "text": "Adjust dose for severe renal impairment."},
            {"title": "Hepatic Impairment", "text": "No data are available."},
        ]
        result = build_clinical_dosing_intelligence(self.dailymed(sections), {})
        self.assertEqual({x["domain"] for x in result["records"]}, {
            "pediatric_dosing", "geriatric_dosing", "pregnancy_dosing",
            "lactation_dosing", "renal_dosing", "hepatic_dosing",
        })

    def test_openfda_provenance_and_scope(self):
        fda = {"status": "success", "labels": [{
            "set_id": ["fda-set"], "id": ["label-1"], "version": ["2"],
            "effective_time": ["20250101"], "generic_name": ["example"],
            "route": ["ORAL"], "dosage_and_administration": ["Take 5 mg daily."],
        }]}
        result = build_clinical_dosing_intelligence({}, fda)
        item = result["records"][0]
        self.assertEqual(item["source"], "openFDA")
        self.assertEqual(item["provenance"]["label_set_id"], "fda-set")
        self.assertEqual(item["scope"]["route"], "ORAL")

    def test_duplicate_same_source_record_deduplicated(self):
        section = {"title": "Dosage and Administration", "text": "Take 5 mg daily."}
        result = build_clinical_dosing_intelligence(self.dailymed([section, dict(section)]), {})
        self.assertEqual(result["record_count"], 1)

    def test_different_sources_are_retained(self):
        dm = self.dailymed([{"title": "Dosage and Administration", "text": "Take 5 mg daily."}])
        fda = {"status": "success", "labels": [{"set_id": ["fda"], "dosage_and_administration": ["Take 5 mg daily."]}]}
        result = build_clinical_dosing_intelligence(dm, fda)
        self.assertEqual(result["record_count"], 2)
        self.assertEqual({r["source"] for r in result["records"]}, {"DailyMed", "openFDA"})

    def test_empty_source_not_assessed(self):
        result = build_clinical_dosing_intelligence({}, {})
        self.assertEqual(result["status"], "not_assessed")
        self.assertEqual(result["record_count"], 0)

    def test_patient_renal_context_surfaces_renal_dosing(self):
        profile = {"safety": {"clinical_dosing_intelligence": {"records": [
            {"evidence_id": "x", "domain": "renal_dosing", "source": "DailyMed", "text": "Adjust dose.", "provenance": {"label_set_id": "s"}, "scope": {}}
        ]}}}
        result = assess_patient_dosing_context(profile, {"renal_function": {"impairment_status": "moderate"}})
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["regimen_status"], "not_calculated")
        self.assertIsNone(result["regimen"])

    def test_patient_age_surfaces_pediatric_evidence(self):
        profile = {"safety": {"clinical_dosing_intelligence": {"records": [
            {"evidence_id": "p", "domain": "pediatric_dosing", "source": "DailyMed", "text": "Pediatric use.", "provenance": {}, "scope": {}}
        ]}}}
        result = assess_patient_dosing_context(profile, {"age_years": 7})
        self.assertEqual(result["matched_evidence_count"], 1)
        self.assertEqual(result["requested_domains"], ["pediatric_dosing"])

    def test_patient_hepatic_pregnancy_lactation_domains(self):
        profile = {"safety": {"clinical_dosing_intelligence": {"records": [
            {"evidence_id": d, "domain": d, "source": "DailyMed", "text": "Label text.", "provenance": {}, "scope": {}}
            for d in ("hepatic_dosing", "pregnancy_dosing", "lactation_dosing")
        ]}}}
        result = assess_patient_dosing_context(profile, {
            "hepatic_function": {"impairment_status": "mild"},
            "pregnancy_status": "pregnant", "lactation_status": "breastfeeding",
        })
        self.assertEqual(result["matched_evidence_count"], 3)

    def test_no_context_does_not_invent_dose(self):
        result = assess_patient_dosing_context({"safety": {}}, {})
        self.assertEqual(result["status"], "no_matching_dosing_evidence_found")
        self.assertIsNone(result["regimen"])

    def test_potential_contradiction_is_flagged_not_resolved(self):
        records = [
            {"evidence_id": "a", "domain": "renal_dosing", "source": "DailyMed", "text": "Use is contraindicated in severe renal impairment.", "provenance": {}, "scope": {}},
            {"evidence_id": "b", "domain": "renal_dosing", "source": "openFDA", "text": "Use may be used in renal impairment.", "provenance": {}, "scope": {}},
        ]
        profile = {"safety": {"clinical_dosing_intelligence": {"records": records}}}
        result = assess_patient_dosing_context(profile, {"renal_function": {"impairment_status": "severe"}})
        self.assertEqual(result["conflict_assessment"]["status"], "review_required")
        self.assertEqual(len(result["conflict_assessment"]["conflicts"]), 1)

    def test_invalid_context_rejected_by_shared_validator(self):
        with self.assertRaises(ValueError):
            assess_patient_dosing_context({"safety": {}}, {"age_years": 999})

    def test_dose_tokens_are_not_interpreted_as_regimen(self):
        result = build_clinical_dosing_intelligence(self.dailymed([
            {"title": "Dosage and Administration", "text": "Take 2 tablets (10 mg) every 12 hours."}
        ]), {})
        self.assertIn("10 mg", result["records"][0]["extracted_features"]["dose_quantity_tokens"])
        self.assertTrue(result["interpretation_policy"]["numeric_tokens_are_not_independently_interpreted"])

    def test_drug_record_has_dosing_contract(self):
        record = DrugRecord().to_dict()
        self.assertEqual(record["safety"]["clinical_dosing_intelligence"]["status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
