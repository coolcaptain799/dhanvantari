
import json
import unittest
from copy import deepcopy
from pathlib import Path

from engine.pubchem import extract_pubchem_adme
from engine.pubchem_mapper import map_pubchem_to_adme
from engine.pubchem_evidence import map_pubchem_to_evidence


FIXTURE = (
    Path(__file__).resolve().parent.parent
    / "pubchem_acetaminophen_adme.json"
)


class TestPubChemEvidenceProvenance(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with FIXTURE.open(encoding="utf-8") as file:
            cls.data = json.load(file)

        cls.raw_record = cls.data["Record"]

        cls.extracted = extract_pubchem_adme(cls.raw_record)
        cls.mapped = map_pubchem_to_adme(cls.extracted)

        cls.evidence = map_pubchem_to_evidence(
            cls.extracted,
            cls.mapped,
        )

    def test_wrapper_and_raw_record_consistency(self):
        wrapped = extract_pubchem_adme(self.data)

        self.assertEqual(wrapped, self.extracted)

    def test_absorption_reference_resolution(self):
        item = self.evidence["absorption.bioavailability"]

        references = item.evidence["references"]

        self.assertTrue(
            any(
                isinstance(ref, dict)
                and ref.get("ReferenceNumber") == 54
                and ref.get("SourceName") == "DrugBank"
                for ref in references
            )
        )

    def test_tissue_distribution_multiple_sources(self):
        item = self.evidence["distribution.tissue_distribution"]

        observations = item.evidence["source_observations"]

        reference_numbers = [
            observation["reference_numbers"]
            for observation in observations
        ]

        self.assertIn([54], reference_numbers)
        self.assertIn([83], reference_numbers)

        matched_text = " ".join(
            observation["matched_text"]
            for observation in observations
        )

        self.assertIn("widely distributed", matched_text)
        self.assertIn("rapidly and uniformly distributed", matched_text)

    def test_other_distribution_drugbank_reference(self):
        item = self.evidence[
            "distribution.other_distribution_information"
        ]

        self.assertIn(
            54,
            item.evidence["reference_numbers"],
        )

        self.assertIn(
            "10 to 20%",
            item.value,
        )

    def test_half_life_observations_remain_distinct(self):
        item = self.evidence["elimination.half_life"]

        observations = item.evidence["source_observations"]

        self.assertEqual(len(observations), 2)

        reference_numbers = [
            observation["reference_numbers"]
            for observation in observations
        ]

        self.assertIn([54], reference_numbers)
        self.assertIn([83], reference_numbers)

        self.assertIn("2.5 h", observations[0]["matched_text"])
        self.assertIn(
            "1-3 hours",
            observations[1]["matched_text"],
        )

        self.assertIn("overdose", item.value.lower())
        self.assertIn("therapeutic dose", item.value.lower())

    def test_expected_evidence_field_count(self):
        self.assertEqual(len(self.evidence), 12)

    def test_extraction_does_not_mutate_input(self):
        original = deepcopy(self.raw_record)

        extract_pubchem_adme(self.raw_record)

        self.assertEqual(self.raw_record, original)


if __name__ == "__main__":
    unittest.main()
