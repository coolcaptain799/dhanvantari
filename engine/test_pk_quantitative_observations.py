"""Regression tests for conservative, provenance-preserving PK extraction."""
import unittest

from engine.pharmacokinetics import (
    _extract_explicit_quantitative_pk_parameters,
    extract_adme_from_sections,
)


class TestQuantitativePKObservations(unittest.TestCase):
    def test_extracts_explicit_named_parameters_with_units(self):
        sentences = [
            "Cmax was 4.2 mg/L after administration.",
            "Tmax was 2.5 hours.",
            "AUC0-inf was 18.4 mg*h/L.",
            "The elimination half-life is 7 hours.",
            "Systemic clearance was 12 mL/min/kg.",
            "The volume of distribution was 35 L.",
        ]
        observations = _extract_explicit_quantitative_pk_parameters(sentences)
        by_parameter = {item["parameter"]: item for item in observations}
        self.assertEqual(
            set(by_parameter),
            {"Cmax", "Tmax", "AUC", "half_life", "clearance", "volume_of_distribution"},
        )
        self.assertEqual(by_parameter["Cmax"]["value"], "4.2")
        self.assertEqual(by_parameter["Cmax"]["unit"], "mg/L")
        self.assertEqual(by_parameter["Tmax"]["unit"], "hours")
        self.assertEqual(by_parameter["AUC"]["value"], "18.4")
        self.assertEqual(by_parameter["half_life"]["value"], "7")
        self.assertEqual(by_parameter["clearance"]["value"], "12")
        self.assertEqual(by_parameter["volume_of_distribution"]["unit"], "L")

    def test_preserves_source_sentence_and_evidence_classification(self):
        sentence = "Cmax was 4.2 mg/L in healthy volunteers."
        item = _extract_explicit_quantitative_pk_parameters([sentence])[0]
        self.assertEqual(item["source_text"], sentence)
        self.assertEqual(item["source"], "DailyMed")
        self.assertEqual(item["evidence_type"], "label_derived_observation")
        self.assertEqual(item["interpretation_status"], "not_clinically_interpreted")

    def test_does_not_infer_values_without_explicit_parameter_and_unit(self):
        sentences = [
            "The drug reached peak concentrations rapidly.",
            "The concentration was 4.2 after dosing.",
            "The half-life is prolonged.",
            "Clearance was reduced.",
        ]
        self.assertEqual(_extract_explicit_quantitative_pk_parameters(sentences), [])

    def test_deduplicates_exact_repeated_observations(self):
        sentence = "Tmax was 2 hours."
        result = _extract_explicit_quantitative_pk_parameters([sentence, sentence])
        self.assertEqual(len(result), 1)

    def test_adds_quantitative_field_without_changing_no_source_status(self):
        result = extract_adme_from_sections([])
        self.assertEqual(result["status"], "no_pharmacokinetics_source")
        self.assertEqual(result["quantitative_parameters"], [])


if __name__ == "__main__":
    unittest.main()
