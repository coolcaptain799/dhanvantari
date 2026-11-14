"""Tests for provenance-preserving PubChem toxicology extraction."""
import copy
import unittest

from engine.pubchem import extract_pubchem_toxicology_annotations


class TestPubChemToxicologyAnnotations(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "Record": {
                "Reference": [
                    {"ReferenceNumber": 7, "SourceName": "Example source", "URL": "https://example.org/study"}
                ],
                "Section": [
                    {
                        "TOCHeading": "Toxicity",
                        "Section": [
                            {
                                "TOCHeading": "Carcinogenicity",
                                "Information": [
                                    {
                                        "Name": "Carcinogenicity",
                                        "Value": {"StringWithMarkup": [{"String": "A study reported no evidence under the tested conditions."}]},
                                        "ReferenceNumber": [7],
                                    }
                                ],
                            },
                            {
                                "TOCHeading": "Acute Toxicity",
                                "Information": [
                                    {
                                        "Name": "Acute toxicity",
                                        "Value": {"StringWithMarkup": [{"String": "Acute oral toxicity was evaluated in a preclinical study."}]},
                                    }
                                ],
                            },
                        ],
                    }
                ],
            }
        }

    def test_extracts_nested_toxicology_with_domain_and_path(self):
        result = extract_pubchem_toxicology_annotations(self.payload)
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["annotation_count"], 2)
        self.assertIn("carcinogenicity", result["coverage_by_domain"])
        self.assertIn("acute_toxicity", result["coverage_by_domain"])
        self.assertEqual(result["annotations"][0]["section_path"], ["Toxicity", "Carcinogenicity"])

    def test_resolves_pubchem_reference_numbers(self):
        result = extract_pubchem_toxicology_annotations(self.payload)
        item = result["annotations"][0]
        self.assertEqual(item["reference_numbers"], [7])
        self.assertEqual(item["reference_records"][0]["SourceName"], "Example source")

    def test_does_not_assign_unjustified_evidence_type_or_safety_conclusion(self):
        result = extract_pubchem_toxicology_annotations(self.payload)
        item = result["annotations"][0]
        self.assertEqual(item["evidence_type"], "unknown")
        self.assertEqual(item["interpretation_status"], "source_text_only")
        self.assertNotIn("safe", item)
        self.assertNotIn("hazard_classification", item)

    def test_missing_toxicology_is_not_interpreted_as_safe(self):
        result = extract_pubchem_toxicology_annotations({"Record": {"Section": []}})
        self.assertEqual(result["status"], "no_matching_annotations")
        self.assertEqual(result["annotation_count"], 0)

    def test_invalid_payload_is_reported(self):
        result = extract_pubchem_toxicology_annotations(None)
        self.assertEqual(result["status"], "invalid_source_payload")

    def test_extraction_does_not_mutate_source_payload(self):
        original = copy.deepcopy(self.payload)
        extract_pubchem_toxicology_annotations(self.payload)
        self.assertEqual(self.payload, original)


if __name__ == "__main__":
    unittest.main()
