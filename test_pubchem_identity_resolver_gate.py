"""PubChem identity validation must fail closed on explicit null status."""
import unittest

from engine.identity_resolver import add_pubchem_identity, create_empty_identity_record


class PubChemIdentityResolverGateTests(unittest.TestCase):
    def test_explicit_null_identity_status_does_not_promote_cid_or_synonyms(self):
        identity = create_empty_identity_record("paracetamol")
        add_pubchem_identity(identity, {
            "status": "success",
            "identity_status": None,
            "cid": 1983,
            "synonyms": ["acetaminophen", "paracetamol"],
            "properties": {"molecular_formula": "C8H9NO2"},
        })
        self.assertIsNone(identity["identifiers"]["pubchem"])
        self.assertEqual(identity["names"], [])
        self.assertIsNone(identity["sources"]["pubchem"]["identity_status"])
        self.assertIn("record", identity["sources"]["pubchem"])

    def test_omitted_identity_status_preserves_legacy_adapter_compatibility(self):
        identity = create_empty_identity_record("paracetamol")
        add_pubchem_identity(identity, {
            "status": "success",
            "cid": 1983,
            "synonyms": ["acetaminophen"],
            "properties": {"molecular_formula": "C8H9NO2"},
        })
        self.assertEqual(identity["identifiers"]["pubchem"], 1983)
        self.assertEqual(identity["names"][0]["name"], "acetaminophen")

    def test_validated_identity_status_promotes_pubchem_data(self):
        identity = create_empty_identity_record("paracetamol")
        add_pubchem_identity(identity, {
            "status": "partial_success",
            "identity_status": "validated_name_match",
            "cid": 1983,
            "synonyms": ["acetaminophen"],
            "properties": {"molecular_formula": "C8H9NO2"},
        })
        self.assertEqual(identity["identifiers"]["pubchem"], 1983)
        self.assertEqual(identity["names"][0]["name"], "acetaminophen")
        self.assertEqual(
            identity["sources"]["pubchem"]["properties"]["molecular_formula"],
            "C8H9NO2",
        )


if __name__ == "__main__":
    unittest.main()
