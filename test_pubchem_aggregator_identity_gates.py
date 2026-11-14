import unittest

from database.drug_record import DrugRecord
from engine.aggregator import (
    _eligible_pubchem_cid,
    _populate_pubchem,
    _populate_pubchem_physicochemical,
    _pubchem_identity_is_eligible,
)


class PubChemAggregatorIdentityGateTests(unittest.TestCase):
    def test_only_validated_explicit_identity_status_is_eligible(self):
        self.assertTrue(_pubchem_identity_is_eligible({
            "identity_status": "validated_name_match"
        }))

        for status in ("unverified", "ambiguous", "inconclusive", "unexpected"):
            with self.subTest(status=status):
                self.assertFalse(_pubchem_identity_is_eligible({
                    "identity_status": status
                }))

    def test_legacy_response_without_identity_status_remains_eligible(self):
        self.assertTrue(_pubchem_identity_is_eligible({"status": "success"}))

    def test_explicit_null_identity_status_fails_closed(self):
        self.assertFalse(_pubchem_identity_is_eligible({"identity_status": None}))

    def test_cid_is_available_only_for_eligible_identity(self):
        self.assertEqual(
            _eligible_pubchem_cid({
                "identity_status": "validated_name_match",
                "cid": 1983,
            }),
            1983,
        )
        for status in ("unverified", "ambiguous", "inconclusive", "unexpected"):
            with self.subTest(status=status):
                self.assertIsNone(_eligible_pubchem_cid({
                    "identity_status": status,
                    "cid": 1983,
                }))
        self.assertEqual(_eligible_pubchem_cid({"cid": 1983}), 1983)

    def test_inconclusive_result_does_not_populate_chemistry_or_cid(self):
        record = DrugRecord()
        _populate_pubchem(record, {
            "status": "success",
            "identity_status": "inconclusive",
            "cid": 1983,
            "molecular_formula": "C8H9NO2",
            "molecular_weight": 151.16,
            "canonical_smiles": "CC(=O)NC1=CC=C(C=C1)O",
            "inchi": "InChI=1S/example",
            "inchikey": "EXAMPLE",
        })
        self.assertIsNone(record.chemistry.get("molecular_formula"))
        self.assertIsNone(record.chemistry.get("molecular_weight"))
        self.assertIsNone(record.chemistry.get("smiles"))
        self.assertIsNone(record.chemistry.get("other_identifiers", {}).get("pubchem_cid"))

    def test_inconclusive_result_does_not_populate_physicochemical_descriptors(self):
        record = DrugRecord()
        original = dict(record.physicochemical_properties)
        _populate_pubchem_physicochemical(record, {
            "status": "success",
            "identity_status": "inconclusive",
            "cid": 1983,
            "xlogp": 0.5,
            "topological_polar_surface_area": 49.3,
            "hydrogen_bond_donor_count": 2,
            "hydrogen_bond_acceptor_count": 2,
            "rotatable_bond_count": 1,
        })
        self.assertEqual(record.physicochemical_properties, original)

    def test_validated_identity_still_populates_chemistry(self):
        record = DrugRecord()
        _populate_pubchem(record, {
            "status": "success",
            "identity_status": "validated_name_match",
            "cid": 1983,
            "molecular_formula": "C8H9NO2",
        })
        self.assertEqual(record.chemistry["molecular_formula"], "C8H9NO2")
        self.assertEqual(record.chemistry["other_identifiers"]["pubchem_cid"], 1983)


if __name__ == "__main__":
    unittest.main()
