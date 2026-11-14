import unittest

from database.drug_record import DrugRecord
from engine.evidence_engine import collect_evidence_records, classify_evidence_domains
from engine.moa_aggregator import (
    _get_metadata,
    build_chembl_pharmacodynamics,
    build_moa_record,
)


class ChEMBLMechanismMetadataTests(unittest.TestCase):
    def setUp(self):
        self.raw = {
            "status": "success",
            "mechanisms": [{
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "action_type": "INHIBITOR",
                "mechanism_of_action": "Inhibits target 1",
                "direct_interaction": 1,
                "molecular_mechanism": "Competitive inhibition",
                "disease_efficacy": "Established in the source record",
                "mechanism_comment": "Source mechanism comment",
                "selectivity_comment": "Selective for target 1",
                "binding_site_comment": "Orthosteric binding site",
                "mechanism_refs": [{"ref_type": "PMID", "ref_id": "123456"}],
            }],
            "targets": [{
                "target_chembl_id": "CHEMBL_T1",
                "target": {
                    "status": "success",
                    "preferred_name": "Target 1",
                    "target_type": "SINGLE PROTEIN",
                    "organism": "Homo sapiens",
                    "tax_id": 9606,
                },
            }],
            "bioactivities": [],
            "bioactivity_retrieval": {"status": "success", "count": 0},
        }

    def test_normalized_pd_preserves_all_mechanism_metadata(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        mechanism = pd["mechanisms"][0]
        for key in (
            "direct_interaction", "molecular_mechanism", "disease_efficacy",
            "mechanism_comment", "selectivity_comment",
            "binding_site_comment", "mechanism_refs",
        ):
            self.assertEqual(mechanism[key], self.raw["mechanisms"][0][key])

    def test_moa_evidence_preserves_mechanism_metadata(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        moa, _ = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            normalized_chembl_pd=pd,
        )
        chembl_evidence = moa["target_mechanism_evidence"]
        self.assertEqual(len(chembl_evidence), 1)
        metadata = _get_metadata(chembl_evidence[0])
        self.assertEqual(metadata["selectivity_comment"], "Selective for target 1")
        self.assertEqual(metadata["binding_site_comment"], "Orthosteric binding site")
        self.assertEqual(
            metadata["mechanism_refs"],
            [{"ref_type": "PMID", "ref_id": "123456"}],
        )

    def test_record_evidence_inventory_retains_chembl_mechanism_provenance(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        moa, _ = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            normalized_chembl_pd=pd,
        )
        record = DrugRecord()
        record.pharmacology["pharmacodynamics"]["chembl"] = pd
        record.pharmacology["mechanism_of_action"] = moa
        evidence = collect_evidence_records(record)
        chembl_items = [item for item in evidence if getattr(item, "source", None) == "ChEMBL"
                        or (isinstance(item, dict) and item.get("source") == "ChEMBL")]
        self.assertTrue(chembl_items)
        self.assertTrue(any(
            "mechanism_refs" in _get_metadata(item) for item in chembl_items
        ))
        evidence_with_paths = collect_evidence_records(record, include_paths=True)
        chembl_with_paths = [
            (item, path)
            for item, path in evidence_with_paths
            if getattr(item, "source", None) == "ChEMBL"
            or (isinstance(item, dict) and item.get("source") == "ChEMBL")
        ]
        self.assertTrue(any(
            "pharmacodynamics" in classify_evidence_domains(item, path)
            or "mechanism_of_action" in classify_evidence_domains(item, path)
            for item, path in chembl_with_paths
        ))


if __name__ == "__main__":
    unittest.main()
