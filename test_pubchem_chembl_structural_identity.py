import unittest
from types import SimpleNamespace

from engine.aggregator import _assess_chembl_molecular_identity


class TestChemblMolecularIdentityAssessment(unittest.TestCase):
    def make_record(self, pubchem_key=None):
        return SimpleNamespace(chemistry={"inchikey": pubchem_key})

    def make_chembl(self, chembl_key=None):
        return {
            "status": "success",
            "molecule": {"standard_inchi_key": chembl_key},
        }

    def test_matching_full_inchikeys_are_matched(self):
        record = self.make_record("BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        result = _assess_chembl_molecular_identity(
            record, self.make_chembl("BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["method"], "full_inchikey_exact_match")

    def test_comparison_is_case_and_whitespace_normalized(self):
        record = self.make_record(" bsynrymUTXBXSQ-uhfffaoysa-n ")
        result = _assess_chembl_molecular_identity(
            record, self.make_chembl("BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        )
        self.assertEqual(result["status"], "matched")

    def test_different_full_inchikeys_are_mismatch(self):
        record = self.make_record("BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        result = _assess_chembl_molecular_identity(
            record, self.make_chembl("RZVAJINKPMORJF-UHFFFAOYSA-N")
        )
        self.assertEqual(result["status"], "mismatch")

    def test_missing_pubchem_key_is_inconclusive(self):
        result = _assess_chembl_molecular_identity(
            self.make_record(), self.make_chembl("BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        )
        self.assertEqual(result["status"], "inconclusive")

    def test_missing_chembl_key_is_inconclusive(self):
        result = _assess_chembl_molecular_identity(
            self.make_record("BSYNRYMUTXBXSQ-UHFFFAOYSA-N"), self.make_chembl()
        )
        self.assertEqual(result["status"], "inconclusive")

    def test_unavailable_chembl_molecule_is_inconclusive(self):
        result = _assess_chembl_molecular_identity(
            self.make_record("BSYNRYMUTXBXSQ-UHFFFAOYSA-N"),
            {"status": "not_found"},
        )
        self.assertEqual(result["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()