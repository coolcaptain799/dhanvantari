import unittest
from types import SimpleNamespace
from unittest.mock import patch

from engine.ddi_identity import assess_ddi_molecular_identity, resolve_ddi_identity
from engine.aggregator import _assess_chembl_molecular_identity


PUBCHEM_ABROCITINIB = "IUEWXNHSKRWHDY-UHFFFAOYSA-N"
CHEMBL_ABROCITINIB = "IUEWXNHSKRWHDY-PHIMTYICSA-N"
CONNECTIVITY_OTHER = "RZVAJINKPMORJF-UHFFFAOYSA-N"


class TestInChIKeyLayerRefinement(unittest.TestCase):
    def pubchem(self, key=PUBCHEM_ABROCITINIB):
        return {"identity_status": "validated_name_match", "inchikey": key}

    def chembl(self, key=CHEMBL_ABROCITINIB):
        return {"status": "success", "standard_inchi_key": key}

    def test_same_connectivity_different_remaining_layers_is_inconclusive(self):
        result = assess_ddi_molecular_identity(
            self.pubchem(), self.chembl()
        )
        self.assertEqual(
            result["status"],
            "connectivity_match_layer_difference_inconclusive",
        )
        self.assertTrue(result["connectivity_match"])
        self.assertFalse(result["full_inchikey_match"])
        self.assertFalse(result["identity_verified"])

    def test_different_connectivity_blocks_are_mismatch(self):
        result = assess_ddi_molecular_identity(
            self.pubchem(), self.chembl(CONNECTIVITY_OTHER)
        )
        self.assertEqual(result["status"], "mismatch")
        self.assertFalse(result["connectivity_match"])

    def test_exact_full_key_is_verified(self):
        result = assess_ddi_molecular_identity(
            self.pubchem(PUBCHEM_ABROCITINIB),
            self.chembl(PUBCHEM_ABROCITINIB),
        )
        self.assertEqual(result["status"], "matched")
        self.assertTrue(result["identity_verified"])

    def test_malformed_key_is_inconclusive(self):
        result = assess_ddi_molecular_identity(
            self.pubchem("not-an-inchikey"), self.chembl()
        )
        self.assertEqual(result["status"], "inconclusive")

    @patch("engine.ddi_identity._retrieve_chembl_molecule")
    @patch("engine.ddi_identity.get_pubchem_record")
    @patch("engine.ddi_identity.normalize_medicine")
    def test_resolver_does_not_call_layer_difference_a_conflict(
        self, normalize, pubchem, chembl
    ):
        normalize.return_value = {"status": "success", "rxnorm_id": "2591476"}
        pubchem.return_value = {
            "status": "success",
            "identity_status": "validated_name_match",
            "cid": 78323835,
            "inchikey": PUBCHEM_ABROCITINIB,
        }
        chembl.return_value = self.chembl()

        result = resolve_ddi_identity("abrocitinib")

        self.assertEqual(result["status"], "resolved")
        self.assertTrue(result["ddi_identity_eligible"])
        self.assertEqual(
            result["molecular_identity"]["status"],
            "connectivity_match_layer_difference_inconclusive",
        )

    def test_profile_aggregator_classifies_layer_difference_as_inconclusive(self):
        record = SimpleNamespace(
            chemistry={"inchikey": PUBCHEM_ABROCITINIB}
        )
        chembl_record = {
            "status": "success",
            "molecule": {"standard_inchi_key": CHEMBL_ABROCITINIB},
        }
        result = _assess_chembl_molecular_identity(record, chembl_record)
        self.assertEqual(
            result["status"],
            "connectivity_match_layer_difference_inconclusive",
        )
        self.assertFalse(result["identity_verified"])


if __name__ == "__main__":
    unittest.main()
