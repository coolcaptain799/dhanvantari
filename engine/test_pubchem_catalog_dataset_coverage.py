"""Regression coverage for every bundled PubChem ADME source fixture.

These tests validate extraction and provenance plumbing only. They do not
certify clinical correctness or completeness of a medicine profile.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from engine.adme_evidence import ADMEEvidence
from engine.pubchem import extract_pubchem_adme
from engine.pubchem_evidence import map_pubchem_to_evidence
from engine.pubchem_mapper import map_pubchem_to_adme


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASETS = tuple(sorted(PROJECT_ROOT.glob("pubchem_*_adme.json")))


def _nonempty_mapped_fields(mapped):
    fields = []
    for domain, values in mapped.items():
        if isinstance(values, dict):
            fields.extend(
                f"{domain}.{name}"
                for name, value in values.items()
                if value not in (None, "", [], {})
            )
        elif values not in (None, "", [], {}):
            fields.append(domain)
    return fields


class TestPubChemCatalogDatasetCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loaded = []
        for path in DATASETS:
            payload = json.loads(path.read_text(encoding="utf-8"))
            record = payload.get("Record")
            extracted = extract_pubchem_adme(payload)
            mapped = map_pubchem_to_adme(extracted)
            evidence = map_pubchem_to_evidence(extracted, mapped)
            cls.loaded.append((path, record, extracted, mapped, evidence))

    def test_all_expected_source_datasets_are_present(self):
        self.assertEqual(len(DATASETS), 10)

    def test_each_dataset_has_a_stable_pubchem_record_identity(self):
        for path, record, *_ in self.loaded:
            with self.subTest(dataset=path.name):
                self.assertIsInstance(record, dict)
                self.assertIsInstance(record.get("RecordNumber"), int)
                self.assertTrue(str(record.get("RecordTitle", "")).strip())

    def test_each_dataset_runs_through_adme_extraction(self):
        for path, record, extracted, mapped, evidence in self.loaded:
            with self.subTest(dataset=path.name):
                self.assertTrue(extracted["absorption"])
                self.assertTrue(_nonempty_mapped_fields(mapped))
                self.assertTrue(evidence)

    def test_each_dataset_produces_structured_provenance(self):
        for path, record, extracted, mapped, evidence in self.loaded:
            with self.subTest(dataset=path.name):
                self.assertTrue(all(isinstance(item, ADMEEvidence) for item in evidence.values()))
                self.assertTrue(all(item.source == "PubChem" for item in evidence.values()))
                self.assertTrue(all(item.evidence is not None for item in evidence.values()))

    def test_ibuprofen_nested_adme_evidence_is_not_missed(self):
        item = next(
            row for row in self.loaded
            if row[0].name == "pubchem_ibuprofen_adme.json"
        )
        _, record, extracted, mapped, evidence = item
        self.assertEqual(record.get("RecordNumber"), 3672)
        self.assertTrue(extracted["absorption"])
        self.assertTrue(mapped["distribution"]["plasma_protein_binding"])
        self.assertTrue(mapped["elimination"]["half_life"])
        self.assertIn("distribution.plasma_protein_binding", evidence)
        self.assertIn("elimination.half_life", evidence)

    def test_source_fixtures_are_not_mutated_by_extraction(self):
        for path, record, *_ in self.loaded:
            with self.subTest(dataset=path.name):
                original = json.loads(path.read_text(encoding="utf-8"))
                before = json.dumps(original, sort_keys=True)
                extract_pubchem_adme(original)
                self.assertEqual(json.dumps(original, sort_keys=True), before)


if __name__ == "__main__":
    unittest.main()
