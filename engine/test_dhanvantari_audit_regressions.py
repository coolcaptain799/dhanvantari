import unittest

from engine.adme_normalizer import _classify_context_compatibility
from engine.pubchem_mapper import _extract_clearance
from engine.pharmacokinetics import _extract_elimination
from engine.adme_comparison import normalize_comparison_value, compare_normalized_values
from database.drug_record import DrugRecord
from engine.aggregator import _populate_fda


class DhanvantariAuditRegressionTests(unittest.TestCase):
    def test_species_detection_uses_whole_words(self):
        self.assertEqual(
            _classify_context_compatibility(
                "The drug was indicated for treatment in adult patients.",
                field_name="elimination.half_life",
            ),
            "compatible",
        )
        self.assertEqual(
            _classify_context_compatibility(
                "The half-life was measured in the rat.",
                field_name="elimination.half_life",
            ),
            "incompatible",
        )

    def test_pubchem_clearance_does_not_fall_back_to_unrelated_text(self):
        self.assertIsNone(
            _extract_clearance("The drug is primarily excreted unchanged in urine.")
        )
        self.assertEqual(
            _extract_clearance("Systemic clearance is 12 L/hour."),
            "Systemic clearance is 12 L/hour.",
        )
        self.assertEqual(
            _extract_clearance(
                "0.27 L/h/kg following an intravenous dose.",
                source_is_clearance_section=True,
            ),
            "0.27 L/h/kg following an intravenous dose.",
        )

    def test_dailymed_clearance_is_extracted_into_dedicated_field(self):
        result = _extract_elimination([
            "The apparent systemic clearance is 15 L/hour.",
            "Approximately 5% of the dose is excreted unchanged in urine.",
        ])
        self.assertEqual(
            result["clearance"],
            "The apparent systemic clearance is 15 L/hour.",
        )
        self.assertIn(
            "The apparent systemic clearance is 15 L/hour.",
            result["other_information"],
        )

    def test_absorption_mechanism_does_not_agree_on_shared_generic_term(self):
        a = normalize_comparison_value(
            "Absorption occurs rapidly by passive diffusion.",
            field_name="absorption.absorption_rate_mechanism",
        )
        b = normalize_comparison_value(
            "Absorption is slow through active transport.",
            field_name="absorption.absorption_rate_mechanism",
        )
        self.assertEqual(
            compare_normalized_values(
                a, b, field_name="absorption.absorption_rate_mechanism"
            ),
            "qualitative_difference",
        )

    def test_fda_pharmacological_classes_are_flattened(self):
        record = DrugRecord()
        _populate_fda(record, {
            "status": "success",
            "labels": [{
                "pharm_class_moa": ["Class A", "Class B"]
            }],
        })
        self.assertEqual(
            record.classification["pharmacological_class"],
            ["Class A", "Class B"],
        )


if __name__ == "__main__":
    unittest.main()
