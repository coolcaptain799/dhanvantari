import unittest
from engine.clinical_regimen_safety_guard import assess_regimen, RegimenGuardError

class TestClinicalRegimenSafetyGuard(unittest.TestCase):
    def item(self, **kw):
        x={"medicine_id":"m1","active_ingredient":"metformin","route":"oral","dosage_form":"tablet","evidence_ids":["dose-1"]}; x.update(kw); return x
    def test_clean_regimen_no_structured_conflict(self):
        r=assess_regimen([self.item()]); self.assertEqual(r["status"],"no_structured_conflict_detected")
    def test_duplicate_ingredient_flagged(self):
        r=assess_regimen([self.item(),self.item(medicine_id="m2")]); self.assertEqual(r["findings"][0]["code"],"DUPLICATE_ACTIVE_INGREDIENT")
    def test_explicit_contraindication_flagged(self):
        e=[{"evidence_id":"label-1","category":"contraindication","statement":"Explicit contraindication statement.","applies_to_ingredient":"metformin","status":"active","source":"DailyMed"}]
        r=assess_regimen([self.item()],e); self.assertEqual(r["findings"][0]["severity"],"high")
    def test_historical_evidence_not_active_finding(self):
        e=[{"evidence_id":"old","category":"contraindication","statement":"Old statement","applies_to_ingredient":"metformin","status":"historical","source":"label"}]
        self.assertEqual(assess_regimen([self.item()],e)["finding_count"],0)
    def test_unrelated_evidence_not_matched(self):
        e=[{"evidence_id":"x","category":"warning","statement":"Warning","applies_to_ingredient":"aspirin","status":"active","source":"label"}]
        self.assertEqual(assess_regimen([self.item()],e)["finding_count"],0)
    def test_unknown_item_fields_rejected(self):
        with self.assertRaises(RegimenGuardError): assess_regimen([self.item(patient_id="x")])
    def test_invalid_evidence_category_rejected(self):
        e=[{"evidence_id":"x","category":"diagnosis","statement":"x","applies_to_ingredient":"metformin","status":"active","source":"label"}]
        with self.assertRaises(RegimenGuardError): assess_regimen([self.item()],e)
    def test_ddi_explicit_recommendation_surfaced(self):
        ddi={"clinical_recommendations":[{"recommendation":"Review combination","evidence_ids":["ddi-1"]}]}
        r=assess_regimen([self.item()],ddi_assessment=ddi); self.assertEqual(r["findings"][0]["code"],"DDI_RECOMMENDATION_REVIEW")
    def test_not_persisted(self): self.assertEqual(assess_regimen([self.item()])["persistence"],"not_persisted")
    def test_no_finding_not_safety_claim(self): self.assertIn("does not establish",assess_regimen([self.item()])["limitations"][0])
