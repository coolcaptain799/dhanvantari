import unittest
from unittest.mock import patch

from engine.ddi_identity import (
    assess_ddi_molecular_identity,
    resolve_ddi_identity,
)


PUBCHEM_KEY = "BSYNRYMUTXBXSQ-UHFFFAOYSA-N"
CHEMBL_KEY = "BSYNRYMUTXBXSQ-UHFFFAOYSA-N"
OTHER_KEY = "RZVAJINKPMORJF-UHFFFAOYSA-N"


class TestDDIMolecularIdentityAssessment(unittest.TestCase):
    def test_matching_full_inchikeys(self):
        result = assess_ddi_molecular_identity(
            {"identity_status": "validated_name_match", "inchikey": PUBCHEM_KEY},
            {"status": "success", "standard_inchi_key": CHEMBL_KEY},
        )
        self.assertEqual(result["status"], "matched")

    def test_different_full_inchikeys(self):
        result = assess_ddi_molecular_identity(
            {"identity_status": "validated_name_match", "inchikey": PUBCHEM_KEY},
            {"status": "success", "standard_inchi_key": OTHER_KEY},
        )
        self.assertEqual(result["status"], "mismatch")

    def test_case_and_whitespace_are_normalized(self):
        result = assess_ddi_molecular_identity(
            {"identity_status": "validated_name_match", "inchikey": f" {PUBCHEM_KEY.lower()} "},
            {"status": "success", "standard_inchi_key": CHEMBL_KEY},
        )
        self.assertEqual(result["status"], "matched")

    def test_unvalidated_pubchem_is_inconclusive(self):
        result = assess_ddi_molecular_identity(
            {"identity_status": "inconclusive", "inchikey": PUBCHEM_KEY},
            {"status": "success", "standard_inchi_key": CHEMBL_KEY},
        )
        self.assertEqual(result["status"], "inconclusive")

    def test_missing_key_is_inconclusive(self):
        result = assess_ddi_molecular_identity(
            {"identity_status": "validated_name_match"},
            {"status": "success", "standard_inchi_key": CHEMBL_KEY},
        )
        self.assertEqual(result["status"], "inconclusive")


class TestDDIIdentityResolution(unittest.TestCase):
    def pubchem(self, key=PUBCHEM_KEY, status="validated_name_match"):
        return {
            "status": "success",
            "identity_status": status,
            "cid": 2244 if status == "validated_name_match" else None,
            "inchikey": key,
            "synonyms": ["test medicine"],
        }

    @patch("engine.ddi_identity._retrieve_chembl_molecule")
    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_rxnorm_resolution_with_structural_match(self, normalize, pubchem, chembl):
        normalize.return_value = {"status": "success", "rxnorm_id": "123", "normalized_name": "test medicine"}
        pubchem.return_value = self.pubchem()
        chembl.return_value = {"status": "success", "chembl_id": "CHEMBL1", "standard_inchi_key": CHEMBL_KEY}

        result = resolve_ddi_identity("test medicine")

        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["resolved_by"], "RxNorm")
        self.assertEqual(result["molecular_identity"]["status"], "matched")
        self.assertTrue(result["ddi_identity_eligible"])
        pubchem.assert_called_once_with("test medicine", expected_rxnorm_id="123")

    @patch("engine.ddi_identity._retrieve_chembl_molecule")
    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_structural_mismatch_blocks_ddi_identity(self, normalize, pubchem, chembl):
        normalize.return_value = {"status": "success", "rxnorm_id": "123"}
        pubchem.return_value = self.pubchem()
        chembl.return_value = {"status": "success", "chembl_id": "CHEMBL2", "standard_inchi_key": OTHER_KEY}

        result = resolve_ddi_identity("test medicine")

        self.assertEqual(result["status"], "identity_conflict")
        self.assertFalse(result["ddi_identity_eligible"])

    @patch("engine.ddi_identity._retrieve_chembl_molecule")
    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_inconclusive_structure_preserves_rxnorm_resolution(self, normalize, pubchem, chembl):
        normalize.return_value = {"status": "success", "rxnorm_id": "123"}
        pubchem.return_value = self.pubchem()
        chembl.return_value = {"status": "not_found"}

        result = resolve_ddi_identity("test medicine")

        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["molecular_identity"]["status"], "inconclusive")

    @patch("engine.ddi_identity._retrieve_chembl_molecule")
    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_pubchem_fallback_requires_validated_identity(self, normalize, pubchem, chembl):
        normalize.return_value = {"status": "not_found"}
        pubchem.return_value = self.pubchem()
        chembl.return_value = {"status": "success", "chembl_id": "CHEMBL1", "standard_inchi_key": CHEMBL_KEY}

        result = resolve_ddi_identity("test medicine")

        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["resolved_by"], "PubChem")

    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_unverified_pubchem_does_not_resolve(self, normalize, pubchem):
        normalize.return_value = {"status": "not_found"}
        pubchem.return_value = self.pubchem(status="unverified")

        result = resolve_ddi_identity("test medicine")

        self.assertEqual(result["status"], "unresolved")
        self.assertFalse(result["ddi_identity_eligible"])

    @patch("engine.ddi_identity.normalize_medicine")
    def test_empty_name_returns_error_without_lookup(self, normalize):
        result = resolve_ddi_identity("  ")
        self.assertEqual(result["status"], "error")
        normalize.assert_not_called()

    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_combination_term_requires_component_resolution_before_ddi_lookup(
        self, normalize, pubchem
    ):
        for term in (
            "ingredient A/ingredient B",
            "ingredient A + ingredient B",
        ):
            with self.subTest(term=term):
                result = resolve_ddi_identity(term)

                self.assertEqual(result["status"], "requires_component_resolution")
                self.assertEqual(result["entity_type"], "combination")
                self.assertEqual(result["components"], ["ingredient a", "ingredient b"])
                self.assertFalse(result["ddi_identity_eligible"])

        normalize.assert_not_called()
        pubchem.assert_not_called()


    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_provider_exception_details_are_not_returned_in_identity_payload(self, normalize, pubchem):
        normalize.side_effect = RuntimeError("PRIVATE_TOKEN rxnorm.invalid")
        pubchem.side_effect = RuntimeError("PRIVATE_TOKEN pubchem.invalid")
        result = resolve_ddi_identity("example medicine")
        serialized = str(result)
        self.assertNotIn("PRIVATE_TOKEN", serialized)
        self.assertNotIn("rxnorm.invalid", serialized)
        self.assertNotIn("pubchem.invalid", serialized)

if __name__ == "__main__":
    unittest.main()