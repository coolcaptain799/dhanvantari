import unittest
from unittest.mock import patch

from APIs import pubchem
from engine.identity_resolver import create_empty_identity_record, add_pubchem_identity
from engine.aggregator import _populate_pubchem
from database.drug_record import DrugRecord


class PubChemRecordEnrichmentTests(unittest.TestCase):
    @patch("APIs.pubchem.get_properties_by_cid")
    @patch("APIs.pubchem.get_synonyms_by_cid")
    @patch("APIs.pubchem.get_cids_by_name")
    def test_complete_record_exposes_aggregator_chemistry_fields(
        self, mock_cids, mock_synonyms, mock_properties
    ):
        mock_cids.return_value = {"status": "success", "cids": [1983]}
        mock_synonyms.return_value = {"status": "success", "synonyms": ["Acetaminophen"]}
        mock_properties.return_value = {
            "status": "success",
            "properties": {
                "MolecularFormula": "C8H9NO2",
                "MolecularWeight": 151.16,
                "CanonicalSMILES": "CC(=O)NC1=CC=C(C=C1)O",
                "IsomericSMILES": "CC(=O)NC1=CC=C(C=C1)O",
                "InChI": "InChI=1S/example",
                "InChIKey": "EXAMPLE",
            },
        }

        result = pubchem.get_pubchem_record("acetaminophen")

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["molecular_formula"], "C8H9NO2")
        self.assertEqual(result["molecular_weight"], 151.16)
        self.assertEqual(result["canonical_smiles"], "CC(=O)NC1=CC=C(C=C1)O")
        self.assertEqual(result["inchi"], "InChI=1S/example")
        self.assertEqual(result["inchikey"], "EXAMPLE")

    @patch("APIs.pubchem.get_properties_by_cid")
    @patch("APIs.pubchem.get_synonyms_by_cid")
    @patch("APIs.pubchem.get_cids_by_name")
    def test_partial_enrichment_is_explicit_and_keeps_cid(
        self, mock_cids, mock_synonyms, mock_properties
    ):
        mock_cids.return_value = {"status": "success", "cids": [1983]}
        mock_synonyms.return_value = {"status": "error", "message": "timeout"}
        mock_properties.return_value = {
            "status": "success",
            "properties": {"MolecularFormula": "C8H9NO2"},
        }

        result = pubchem.get_pubchem_record("acetaminophen")

        self.assertEqual(result["status"], "partial_success")
        self.assertEqual(result["identity_status"], "unverified")
        self.assertIsNone(result["cid"])
        self.assertEqual(result["candidate_cid"], 1983)
        self.assertEqual(result["candidate_cids"], [1983])
        self.assertEqual(result["synonyms_status"], "error")
        self.assertEqual(result["properties_status"], "not_requested")
        self.assertEqual(result["properties"], {})
        self.assertNotIn("molecular_formula", result)
        mock_properties.assert_not_called()

    @patch("APIs.pubchem.get_properties_by_cid")
    @patch("APIs.pubchem.get_synonyms_by_cid")
    @patch("APIs.pubchem.get_cids_by_name")
    def test_exact_candidate_plus_unchecked_candidate_is_inconclusive(
        self, mock_cids, mock_synonyms, mock_properties
    ):
        mock_cids.return_value = {"status": "success", "cids": [1983, 2244]}
        mock_synonyms.side_effect = [
            {"status": "success", "synonyms": ["Acetaminophen"]},
            {"status": "error", "message": "timeout"},
        ]

        result = pubchem.get_pubchem_record("acetaminophen")

        self.assertEqual(result["status"], "partial_success")
        self.assertEqual(result["identity_status"], "inconclusive")
        self.assertIsNone(result["cid"])
        self.assertEqual(result["candidate_cid"], 1983)
        self.assertEqual(result["candidate_cids"], [1983, 2244])
        self.assertEqual(result["identity_evidence"]["status"], "inconclusive")
        self.assertEqual(len(result["identity_evidence"]["candidate_checks"]), 2)
        self.assertEqual(result["properties_status"], "not_requested")
        mock_properties.assert_not_called()

    def test_identity_resolver_preserves_partial_pubchem_identity(self):
        identity = create_empty_identity_record("acetaminophen")
        add_pubchem_identity(identity, {
            "status": "partial_success",
            "cid": 1983,
            "synonyms": [],
            "properties": {"MolecularFormula": "C8H9NO2"},
            "synonyms_status": "error",
            "properties_status": "success",
            "synonyms_error": "timeout",
        })
        self.assertEqual(identity["identifiers"]["pubchem"], 1983)
        self.assertEqual(identity["sources"]["pubchem"]["status"], "partial_success")

    def test_unverified_pubchem_identity_is_preserved_but_not_promoted(self):
        identity = create_empty_identity_record("acetaminophen")
        pubchem_record = {
            "status": "partial_success",
            "identity_status": "inconclusive",
            "cid": None,
            "candidate_cids": [1983, 2244],
            "candidate_checks": [
                {"cid": 1983, "status": "success", "exact_match": True},
                {"cid": 2244, "status": "error", "message": "timeout"},
            ],
            "identity_evidence": {"reason": "candidate_check_incomplete"},
            "synonyms": ["Acetaminophen"],
            "properties": {"MolecularFormula": "C8H9NO2"},
        }

        add_pubchem_identity(identity, pubchem_record)

        self.assertIsNone(identity["identifiers"]["pubchem"])
        self.assertEqual(identity["names"], [])
        self.assertNotIn("properties", identity["sources"]["pubchem"])
        self.assertEqual(
            identity["sources"]["pubchem"]["identity_status"],
            "inconclusive",
        )
        self.assertEqual(
            identity["sources"]["pubchem"]["record"],
            pubchem_record,
        )

    def test_validated_identity_with_partial_property_retrieval_promotes_cid(self):
        identity = create_empty_identity_record("acetaminophen")
        add_pubchem_identity(identity, {
            "status": "partial_success",
            "identity_status": "validated_name_match",
            "cid": 1983,
            "synonyms": ["Acetaminophen"],
            "properties": {},
            "properties_status": "error",
        })

        self.assertEqual(identity["identifiers"]["pubchem"], 1983)
        self.assertEqual(identity["sources"]["pubchem"]["identity_status"], "validated_name_match")
        self.assertEqual(len(identity["names"]), 1)

    def test_aggregator_accepts_partial_pubchem_chemistry(self):
        record = DrugRecord()
        _populate_pubchem(record, {
            "status": "partial_success",
            "cid": 1983,
            "molecular_formula": "C8H9NO2",
            "molecular_weight": 151.16,
            "canonical_smiles": "CC(=O)NC1=CC=C(C=C1)O",
            "inchi": "InChI=1S/example",
            "inchikey": "EXAMPLE",
        })
        self.assertEqual(record.chemistry["molecular_formula"], "C8H9NO2")
        self.assertEqual(record.chemistry["other_identifiers"]["pubchem_cid"], 1983)


if __name__ == "__main__":
    unittest.main()