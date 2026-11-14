import unittest

from webapp.server import _compact_identity_payload


class TestCompactIdentityPayload(unittest.TestCase):
    def test_removes_bulk_synonym_arrays_recursively(self):
        source = {
            "status": "resolved",
            "pubchem": {
                "cid": 123,
                "synonyms": ["name", "brand", "long list"],
                "identity_status": "validated_name_match",
            },
            "nested": [{"all_synonyms": ["a", "b"], "inchikey": "ABC"}],
        }
        compact = _compact_identity_payload(source)
        self.assertEqual(compact["pubchem"]["cid"], 123)
        self.assertNotIn("synonyms", compact["pubchem"])
        self.assertNotIn("all_synonyms", compact["nested"][0])
        self.assertEqual(compact["nested"][0]["inchikey"], "ABC")

    def test_does_not_mutate_original_evidence(self):
        source = {"pubchem": {"synonyms": ["a", "b"], "cid": 42}}
        compact = _compact_identity_payload(source)
        self.assertIn("synonyms", source["pubchem"])
        self.assertNotIn("synonyms", compact["pubchem"])

    def test_preserves_identity_and_structural_fields(self):
        source = {
            "status": "identity_conflict",
            "ddi_identity_eligible": False,
            "molecular_identity": {
                "status": "connectivity_match_layer_difference_inconclusive",
                "pubchem_inchikey": "ABC-DEF-GHI",
                "chembl_inchikey": "ABC-XYZ-GHI",
            },
        }
        compact = _compact_identity_payload(source)
        self.assertEqual(compact, source)

    def test_handles_lists_and_tuples(self):
        compact = _compact_identity_payload(({"synonyms": ["x"], "cid": 1},))
        self.assertEqual(compact, [{"cid": 1}])

    def test_handles_scalar_and_none_values(self):
        self.assertIsNone(_compact_identity_payload(None))
        self.assertEqual(_compact_identity_payload("value"), "value")
        self.assertEqual(_compact_identity_payload(12), 12)


if __name__ == "__main__":
    unittest.main()
