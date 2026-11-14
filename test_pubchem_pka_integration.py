import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_pubchem_pka_annotations
from engine.pubchem import extract_pubchem_physicochemical_annotations


class PubChemPkaIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.record = DrugRecord()

    @staticmethod
    def _annotation(text, **overrides):
        item = {
            "text": text,
            "source_section_heading": "Dissociation Constants",
            "section_path": [
                "Chemical and Physical Properties",
                "Experimental Properties",
                "Dissociation Constants",
            ],
            "references": [
                "Dastmalchi S et al; J Sch Pharm, Med Sci Univ Tehran 4: 7-14 (1995)"
            ],
            "reference_records": [
                {
                    "ReferenceNumber": 84,
                    "SourceName": "Hazardous Substances Data Bank (HSDB)",
                    "SourceID": "3001",
                    "Name": "ACETAMINOPHEN",
                    "URL": "https://pubchem.ncbi.nlm.nih.gov/source/hsdb/3001",
                }
            ],
            "reference_numbers": [84],
        }
        item.update(overrides)
        return item

    def _store(self, *items):
        _populate_pubchem_pka_annotations(
            self.record,
            {"dissociation_constants": list(items)},
        )

    def test_realistic_pubchem_annotation_extracts_and_stores_with_provenance(self):
        hsdb_reference = {
            "ReferenceNumber": 84,
            "SourceName": "Hazardous Substances Data Bank (HSDB)",
            "SourceID": "3001",
            "Name": "ACETAMINOPHEN",
            "URL": "https://pubchem.ncbi.nlm.nih.gov/source/hsdb/3001",
        }
        raw_record = {
            "Reference": [hsdb_reference],
            "Section": [
                {
                    "TOCHeading": "Chemical and Physical Properties",
                    "Section": [
                        {
                            "TOCHeading": "Experimental Properties",
                            "Section": [
                                {
                                    "TOCHeading": "Dissociation Constants",
                                    "Information": [
                                        {
                                            "Name": "Dissociation Constants",
                                            "Value": {
                                                "StringWithMarkup": [
                                                    {"String": "pKa = 9.38"}
                                                ]
                                            },
                                            "ReferenceNumber": [84],
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ],
        }

        extracted = extract_pubchem_physicochemical_annotations(
            {"status": "success", "record": raw_record}
        )
        _populate_pubchem_pka_annotations(self.record, extracted)

        observations = self.record.to_dict()["physicochemical_properties"]["pka"]
        self.assertEqual(len(observations), 1)
        observation = observations[0]
        self.assertEqual(observation["value"], 9.38)
        self.assertIsInstance(observation["value"], float)
        self.assertEqual(observation["parameter"], "pKa")
        self.assertEqual(observation["source"], "PubChem PUG-View")
        self.assertEqual(observation["source_section_heading"], "Dissociation Constants")
        self.assertEqual(
            observation["section_path"],
            [
                "Chemical and Physical Properties",
                "Experimental Properties",
                "Dissociation Constants",
            ],
        )
        self.assertEqual(observation["original_text"], "pKa = 9.38")
        self.assertEqual(observation["reference_numbers"], [84])
        self.assertEqual(
            observation["source_database"],
            "Hazardous Substances Data Bank (HSDB)",
        )
        self.assertEqual(observation["reference_records"][0]["SourceID"], "3001")
        self.assertEqual(
            self.record.physicochemical_properties["data_status"],
            "partially_assessed",
        )

    def test_multiple_explicit_pka_values_remain_separate(self):
        self._store(self._annotation("pKa1 = 4.2; pKa2 = 9.1"))

        observations = self.record.physicochemical_properties["pka"]
        self.assertEqual(len(observations), 2)
        self.assertEqual(
            [(item["parameter"], item["value"]) for item in observations],
            [("pKa1", 4.2), ("pKa2", 9.1)],
        )

    def test_unrelated_numeric_text_is_not_misclassified_as_pka(self):
        self._store(self._annotation("Molecular weight = 151.16; melting point = 169 C"))
        self.assertEqual(self.record.physicochemical_properties["pka"], [])
        self.assertEqual(
            self.record.physicochemical_properties["data_status"],
            "not_assessed",
        )

    def test_invalid_annotation_items_are_ignored(self):
        _populate_pubchem_pka_annotations(
            self.record,
            {
                "dissociation_constants": [
                    None,
                    "pKa = 9.38",
                    {},
                    {"text": "   "},
                    {"text": "pKa approximately nine"},
                ]
            },
        )
        self.assertEqual(self.record.physicochemical_properties["pka"], [])

    def test_existing_observations_are_preserved_and_exact_duplicates_are_not_added(self):
        existing = {
            "value": 7.1,
            "parameter": "pKa",
            "source": "Previously reviewed source",
        }
        self.record.physicochemical_properties["pka"].append(existing.copy())
        annotation = self._annotation("pKa = 9.38")

        self._store(annotation)
        self._store(annotation)

        observations = self.record.physicochemical_properties["pka"]
        self.assertEqual(len(observations), 2)
        self.assertEqual(observations[0], existing)
        self.assertEqual(observations[1]["value"], 9.38)

    def test_missing_or_empty_annotations_leave_pka_unassessed(self):
        _populate_pubchem_pka_annotations(self.record, None)
        _populate_pubchem_pka_annotations(self.record, {})
        _populate_pubchem_pka_annotations(
            self.record,
            {"dissociation_constants": []},
        )

        self.assertEqual(self.record.physicochemical_properties["pka"], [])
        self.assertEqual(
            self.record.physicochemical_properties["data_status"],
            "not_assessed",
        )

    def test_annotation_without_reference_metadata_is_still_stored(self):
        self._store(
            {
                "text": "pKa: 6.25",
                "source_section_heading": "pKa",
                "section_path": ["Chemical and Physical Properties", "pKa"],
            }
        )

        observations = self.record.physicochemical_properties["pka"]
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["value"], 6.25)
        self.assertEqual(observations[0]["references"], [])
        self.assertEqual(observations[0]["reference_records"], [])
        self.assertEqual(observations[0]["reference_numbers"], [])

    def test_extractor_accepts_raw_and_wrapped_pubchem_records(self):
        raw_record = {
            "Section": [
                {
                    "TOCHeading": "Dissociation Constants",
                    "Information": [
                        {
                            "Value": {
                                "StringWithMarkup": [{"String": "pKa = 8.0"}]
                            }
                        }
                    ],
                }
            ]
        }

        raw_result = extract_pubchem_physicochemical_annotations(raw_record)
        wrapped_result = extract_pubchem_physicochemical_annotations(
            {"status": "success", "record": raw_record}
        )
        self.assertEqual(raw_result, wrapped_result)
        self.assertEqual(raw_result["dissociation_constants"][0]["text"], "pKa = 8.0")


if __name__ == "__main__":
    unittest.main()