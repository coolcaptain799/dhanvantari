import unittest
from unittest.mock import patch

from APIs.chembl import get_bioactivities
from database.drug_record import DrugRecord
from engine.aggregator import _merge_pharmacodynamics_source
from engine.evidence_engine import collect_evidence_records, classify_evidence_domains
from engine.moa_aggregator import build_chembl_pharmacodynamics, build_moa_record


class PharmacodynamicsFoundationTests(unittest.TestCase):
    def test_drug_record_has_explicit_pd_schema(self):
        record = DrugRecord().to_dict()
        pd = record["pharmacology"]["pharmacodynamics"]
        self.assertEqual(pd["schema_version"], "1.0")
        self.assertEqual(pd["status"], "not_assessed")
        self.assertEqual(pd["quantitative_activities"], [])
        self.assertEqual(pd["data_coverage"]["exposure_response"], "not_implemented")

    @patch("APIs.chembl._get_json")
    def test_chembl_api_preserves_assay_and_document_context(self, mock_get):
        mock_get.return_value = {
            "status": "success",
            "data": {"activities": [{
                "activity_chembl_id": "CHEMBL_ACT1",
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "assay_chembl_id": "CHEMBL_ASSAY1",
                "document_chembl_id": "CHEMBL_DOC1",
                "standard_type": "IC50",
                "standard_value": "125",
                "standard_units": "nM",
                "standard_relation": "=",
                "standard_text": "125 nM",
                "assay_description": "Enzyme inhibition assay",
                "assay_type": "B",
                "assay_organism": "Homo sapiens",
                "assay_tax_id": 9606,
                "target_pref_name": "Target 1",
                "document_year": 2024,
                "document_journal": "Example Journal",
                "pchembl_value": "6.90",
            }]}
        }
        result = get_bioactivities("CHEMBL_M1", limit=10)
        self.assertEqual(result["status"], "success")
        activity = result["activities"][0]
        self.assertEqual(activity["assay_description"], "Enzyme inhibition assay")
        self.assertEqual(activity["standard_relation"], "=")
        self.assertEqual(activity["document_year"], 2024)
        self.assertFalse(result["may_be_truncated"])

    def test_chembl_activity_is_preserved_as_experimental_pd_evidence(self):
        chembl = {
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT1",
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "target_pref_name": "Target 1",
                "assay_chembl_id": "CHEMBL_ASSAY1",
                "assay_description": "Enzyme inhibition assay",
                "assay_type": "B",
                "assay_organism": "Homo sapiens",
                "document_chembl_id": "CHEMBL_DOC1",
                "document_year": 2024,
                "standard_type": "IC50",
                "standard_value": "125",
                "standard_units": "nM",
                "standard_relation": "=",
                "pchembl_value": "6.90",
            }],
            "bioactivity_retrieval": {"requested_limit": 10, "may_be_truncated": False},
        }
        pd = build_chembl_pharmacodynamics(chembl)
        self.assertEqual(pd["status"], "success")
        self.assertEqual(pd["quantitative_activity_count"], 1)
        activity = pd["quantitative_activities"][0]
        self.assertEqual(activity["parameter"], "IC50")
        self.assertEqual(activity["value"], "125")
        self.assertEqual(activity["unit"], "nM")
        self.assertEqual(activity["assay"]["description"], "Enzyme inhibition assay")
        self.assertEqual(activity["document"]["year"], 2024)
        self.assertEqual(activity["evidence_type"], "experimental")
        self.assertIn("not_clinical", activity["interpretation_scope"])

    def test_activity_without_measurement_is_not_promoted_to_quantitative(self):
        pd = build_chembl_pharmacodynamics({
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT2",
                "standard_type": "IC50",
                "standard_value": "not determined",
                "standard_units": "nM",
                "activity_comment": "Inactive",
            }],
        })
        self.assertEqual(pd["status"], "no_evidence")
        self.assertEqual(pd["quantitative_activity_count"], 0)
        self.assertEqual(len(pd["bioactivity_records"]), 1)
        self.assertNotIn("value", pd["bioactivity_records"][0])

    def test_pd_activity_is_discoverable_by_evidence_inventory(self):
        pd = build_chembl_pharmacodynamics({
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT3",
                "standard_type": "Ki",
                "standard_value": "40",
                "standard_units": "nM",
                "assay_chembl_id": "CHEMBL_ASSAY3",
            }],
        })
        record = DrugRecord()
        record.pharmacology["pharmacodynamics"].update(pd)
        evidence = collect_evidence_records(record)
        self.assertEqual(len(evidence), 1)
        self.assertEqual(classify_evidence_domains(evidence[0]), ["pharmacodynamics"])

    @patch("engine.moa_aggregator.build_chembl_pharmacodynamics")
    def test_moa_assembly_reuses_pre_normalized_chembl_pd(self, mock_builder):
        prebuilt = {
            "status": "success",
            "mechanism_count": 0,
            "mechanisms": [],
            "targets": [],
            "quantitative_activities": [],
        }
        record, returned = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            chembl_record={"status": "success", "mechanisms": []},
            normalized_chembl_pd=prebuilt,
        )
        self.assertIs(returned, prebuilt)
        mock_builder.assert_not_called()
        self.assertEqual(record["status"], "no_evidence")

    def test_dailymed_and_chembl_sources_coexist(self):
        record = DrugRecord()
        dailymed = {
            "status": "success",
            "mechanism_of_action": "DailyMed MoA narrative",
            "pharmacodynamics": "DailyMed PD narrative",
        }
        chembl = {
            "status": "success",
            "mechanisms": [],
            "quantitative_activities": [],
        }
        _merge_pharmacodynamics_source(record, "dailymed", dailymed)
        _merge_pharmacodynamics_source(record, "chembl", chembl)
        pd = record.pharmacology["pharmacodynamics"]
        self.assertIs(pd["dailymed"], dailymed)
        self.assertIs(pd["chembl"], chembl)
        self.assertEqual(pd["status"], "available")
        self.assertEqual(pd["data_coverage"]["clinical_pd_narrative"], "available")

    def test_dailymed_moa_is_not_mislabelled_as_12_2_pd(self):
        record = DrugRecord()
        _merge_pharmacodynamics_source(record, "dailymed", {
            "status": "success",
            "mechanism_of_action": "Mechanism section only",
            "pharmacodynamics": None,
        })
        pd = record.pharmacology["pharmacodynamics"]
        self.assertEqual(pd["data_coverage"]["mechanism_evidence"], "available")
        self.assertEqual(pd["data_coverage"]["clinical_pd_narrative"], "no_evidence")


if __name__ == "__main__":
    unittest.main()
