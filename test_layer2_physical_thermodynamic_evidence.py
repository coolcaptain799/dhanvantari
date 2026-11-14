"""Tests for source-preserving physical and thermodynamic annotations."""
import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_pubchem_physical_annotations
from engine.pubchem import extract_pubchem_physicochemical_annotations


class TestPhysicalThermodynamicEvidence(unittest.TestCase):
    def test_extractor_captures_solubility_and_thermal_sections(self):
        payload = {
            "Record": {
                "Reference": [{"ReferenceNumber": 7, "SourceName": "Example source"}],
                "Section": [{
                    "TOCHeading": "Chemical and Physical Properties",
                    "Section": [
                        {"TOCHeading": "Solubility", "Information": [{
                            "Name": "Water solubility",
                            "Value": {"StringWithMarkup": [{"String": "1.2 g/L at 25 °C"}]},
                            "ReferenceNumber": [7],
                        }]},
                        {"TOCHeading": "Melting Point", "Information": [{
                            "Name": "Melting point",
                            "Value": {"StringWithMarkup": [{"String": "169 °C"}]},
                        }]},
                        {"TOCHeading": "Enthalpy of Vaporization", "Information": [{
                            "Name": "Enthalpy of vaporization",
                            "Value": {"StringWithMarkup": [{"String": "54 kJ/mol"}]},
                        }]},
                    ],
                }],
            }
        }
        result = extract_pubchem_physicochemical_annotations(payload)
        items = result["physical_property_annotations"]
        self.assertEqual(len(items), 3)
        self.assertEqual(
            {item["property_category"] for item in items},
            {"solubility", "melting_point", "thermodynamic"},
        )
        solubility = next(item for item in items if item["property_category"] == "solubility")
        self.assertEqual(solubility["reference_numbers"], [7])
        self.assertEqual(solubility["reference_records"][0]["SourceName"], "Example source")

    def test_aggregator_preserves_raw_text_without_guessing_numeric_values(self):
        record = DrugRecord()
        annotations = {
            "physical_property_annotations": [{
                "property_category": "solubility",
                "text": "1.2 g/L at 25 °C",
                "source_section_heading": "Solubility",
                "section_path": ["Chemical and Physical Properties", "Solubility"],
                "references": [],
                "reference_records": [],
                "reference_numbers": [],
            }]
        }
        _populate_pubchem_physical_annotations(record, annotations)
        evidence = record.physical_properties["evidence"]
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["original_text"], "1.2 g/L at 25 °C")
        self.assertEqual(evidence[0]["interpretation_status"], "source_text_preserved_not_normalized")
        self.assertIsNone(record.physical_properties["melting_point"])
        self.assertEqual(record.physical_properties["data_status"], "partially_assessed")

    def test_duplicate_physical_annotations_are_not_added_twice(self):
        record = DrugRecord()
        annotation = {
            "physical_property_annotations": [{
                "property_category": "melting_point",
                "text": "169 °C",
                "source_section_heading": "Melting Point",
                "section_path": ["Melting Point"],
            }]
        }
        _populate_pubchem_physical_annotations(record, annotation)
        _populate_pubchem_physical_annotations(record, annotation)
        self.assertEqual(len(record.physical_properties["evidence"]), 1)


if __name__ == "__main__":
    unittest.main()
