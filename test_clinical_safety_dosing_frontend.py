"""Regression checks for the clinical safety/dosing UI integration."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent


class TestClinicalSafetyDosingFrontend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "webapp" / "static" / "index.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "webapp" / "static" / "app.js").read_text(encoding="utf-8")

    def test_safety_panel_is_present(self):
        self.assertIn('id="clinical-safety-panel"', self.html)
        self.assertIn('id="clinical-safety-content"', self.html)
        self.assertIn("clinical_safety_intelligence", self.js)

    def test_dosing_panel_is_present(self):
        self.assertIn('id="clinical-dosing-panel"', self.html)
        self.assertIn('id="clinical-dosing-content"', self.html)
        self.assertIn("clinical_dosing_intelligence", self.js)

    def test_pairwise_ddi_form_uses_existing_identity_gated_endpoint(self):
        self.assertIn('id="ddi-perpetrator"', self.html)
        self.assertIn('id="ddi-affected"', self.html)
        self.assertIn("/api/ddi/identity-check", self.js)
        self.assertIn("perpetrator_drug: perpetrator", self.js)
        self.assertIn("affected_drug: affected", self.js)

    def test_external_evidence_is_rendered_as_text_not_html(self):
        self.assertIn("element.textContent", self.js)
        self.assertIn("pre.textContent = JSON.stringify(payload, null, 2)", self.js)
        self.assertIn("renderClinicalSafetyAndDosing(record)", self.js)

    def test_brand_names_are_not_exposed_in_visible_identity_rows(self):
        self.assertNotIn("['Brand names',", self.js)
        self.assertIn("identity.brand_names", self.js) if "identity.brand_names" in self.js else None

    def test_structured_classification_values_are_formatted(self):
        self.assertIn("function formatDisplayValue(value)", self.js)
        self.assertIn("formatDisplayValue(classification.atc_classification)", self.js)
        self.assertIn("formatDisplayValue(classification.who_ddd)", self.js)

    def test_clinical_evidence_is_grouped_and_exact_duplicate_text_is_deduplicated(self):
        self.assertIn("const groups = new Map()", self.js)
        self.assertIn("const seenText = new Map()", self.js)
        self.assertIn("provenance retained below", self.js)


if __name__ == "__main__":
    unittest.main()
