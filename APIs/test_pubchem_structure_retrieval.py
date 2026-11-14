import unittest
from unittest.mock import patch

from APIs import pubchem
from database.drug_record import DrugRecord
from engine.aggregator import _populate_pubchem


VALID_SDF = "PubChem SDF\n  generated\n\n  1  0  0  0  0  0            999 V2000\nM  END\n$$$$\n"


class TestPubChemStructureRetrieval(unittest.TestCase):
    def test_rejects_non_integer_cid_without_network(self):
        result = pubchem.get_structure_by_cid("../123")
        self.assertEqual(result["status"], "error")

    @patch("APIs.pubchem._get_text")
    def test_returns_3d_sdf_when_available(self, get_text):
        get_text.return_value = VALID_SDF
        result = pubchem.get_structure_by_cid(1983)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["dimensionality"], "3d")
        self.assertFalse(result["fallback_used"])
        self.assertIn("$$$$", result["record"])

    @patch("APIs.pubchem._get_text")
    def test_labels_2d_fallback_instead_of_calling_it_3d(self, get_text):
        get_text.side_effect = [RuntimeError("3D conformer unavailable"), VALID_SDF]
        result = pubchem.get_structure_by_cid(1983)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["dimensionality"], "2d")
        self.assertTrue(result["fallback_used"])

    @patch("APIs.pubchem._get_text")
    def test_reports_structure_unavailable_after_both_attempts(self, get_text):
        get_text.side_effect = RuntimeError("not found")
        result = pubchem.get_structure_by_cid(1983)
        self.assertEqual(result["status"], "not_available")
        self.assertIsNone(result["record"])
        self.assertEqual(len(result["errors"]), 2)

    def test_populates_structure_and_chemical_name_without_overwriting_existing(self):
        record = DrugRecord()
        record.chemistry["chemical_name"] = "Existing verified name"
        payload = {
            "status": "success",
            "identity_status": "validated_name_match",
            "chemical_name": "new name",
            "isomeric_smiles": "CCO",
            "structure": {
                "status": "success", "source": "PubChem PUG REST",
                "cid": 1983, "format": "SDF", "dimensionality": "3d",
                "content_type": "chemical/x-mdl-sdfile", "record": VALID_SDF,
                "url": "https://example.invalid/structure", "fallback_used": False,
            },
        }
        _populate_pubchem(record, payload)
        self.assertEqual(record.chemistry["chemical_name"], "Existing verified name")
        self.assertEqual(record.chemistry["isomeric_smiles"], "CCO")
        self.assertEqual(record.chemistry["structure_dimensionality"], "3d")
        self.assertEqual(record.chemistry["chemical_structure"]["record"], VALID_SDF)

    def test_unvalidated_identity_does_not_promote_structure(self):
        record = DrugRecord()
        payload = {
            "status": "success", "identity_status": "ambiguous",
            "structure": {"status": "success", "dimensionality": "3d", "record": VALID_SDF},
        }
        _populate_pubchem(record, payload)
        self.assertIsNone(record.chemistry["chemical_structure"])
        self.assertEqual(record.chemistry["structure_status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
