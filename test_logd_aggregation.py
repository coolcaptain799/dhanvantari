"""End-to-end tests for experimental LogD integration in aggregate_medicine().

External data providers are mocked. The real LogD matcher is exercised against
a temporary, controlled CSV dataset so the tests remain deterministic.
"""

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import DEFAULT, patch

import engine.aggregator as aggregator
from engine.logd_engine import attach_logd_observations


IBUPROFEN_SMILES = "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"


class LogDAggregationTests(unittest.TestCase):
    @staticmethod
    def _dataset_file(directory):
        path = Path(directory) / "logd_test_dataset.csv"
        columns = [
            "Name", "SMILES", "type", "logPN", "ref logPN",
            "method logPN", "pKa", "ref pKa", "logPI",
            "ref logPI", "method logPI", "pH", "logD",
            "ref logD", "method logD",
        ]
        row = {
            "Name": "Ibuprofen",
            "SMILES": IBUPROFEN_SMILES,
            "type": "Acid",
            "logPN": "3.97",
            "ref logPN": "1",
            "method logPN": "Shake flask",
            "pKa": "4.9",
            "ref pKa": "1",
            "logPI": "-1.2",
            "ref logPI": "1",
            "method logPI": "Potentiometric",
            "pH": "7.4",
            "logD": "1.44",
            "ref logD": "1",
            "method logD": "Potentiometric",
        }
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerow(row)
        return path

    @staticmethod
    def _pug_view_success():
        reference = {
            "ReferenceNumber": 84,
            "SourceName": "Hazardous Substances Data Bank (HSDB)",
            "SourceID": "3001",
            "Name": "IBUPROFEN",
            "URL": "https://pubchem.ncbi.nlm.nih.gov/source/hsdb/3001",
        }
        return {
            "status": "success",
            "source": "PubChem PUG-View",
            "record": {
                "Reference": [reference],
                "Section": [
                    {
                        "TOCHeading": "Chemical and Physical Properties",
                        "Section": [
                            {
                                "TOCHeading": "Experimental Properties",
                                "Section": [
                                    {
                                        "TOCHeading": "Dissociation Constants",
                                        "Information": [
                                            {
                                                "Name": "Dissociation Constants",
                                                "Value": {
                                                    "StringWithMarkup": [
                                                        {"String": "pKa = 4.9"}
                                                    ]
                                                },
                                                "ReferenceNumber": [84],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
        }

    @staticmethod
    def _patch_targets():
        # Keep identity population, PubChem structure/descriptor population,
        # ChEMBL structure population, pKa extraction/storage, and LogD matching
        # real. Mock unrelated providers and downstream enrichment layers.
        names = (
            "resolve_medication_identity",
            "get_pubchem_record",
            "get_chembl_record",
            "build_chembl_pharmacodynamics",
            "_merge_pharmacodynamics_source",
            "_populate_pharmacodynamics_targets",
            "_populate_who_from_rxclass",
            "get_fda_label_by_generic_name",
            "_populate_fda",
            "get_retrievable_sections",
            "_populate_dailymed",
            "get_pug_view_record_by_cid",
            "extract_pubchem_adme",
            "map_pubchem_to_adme",
            "build_moa_record",
            "_finalize_evidence_assessment",
            "attach_logd_observations",
        )
        return patch.multiple(
            aggregator,
            **{name: DEFAULT for name in names},
        )

    @staticmethod
    def _configure_common_mocks(mocks, identity_type="ingredient"):
        identity = {
            "status": "success",
            "type": identity_type,
            "name": "ibuprofen",
            "resolution_scope": (
                "direct_ingredient"
                if identity_type == "ingredient"
                else "single_ingredient_product"
            ),
        }
        if identity_type == "product_or_brand":
            identity["product_rxnorm_id"] = "123456"

        mocks["resolve_medication_identity"].return_value = identity
        mocks["get_pubchem_record"].return_value = {
            "status": "success",
            "cid": 3672,
            "canonical_smiles": IBUPROFEN_SMILES,
            "xlogp": 3.5,
            "descriptor_metadata": {
                "xlogp": {
                    "source": "PubChem PUG REST",
                    "source_field": "XLogP",
                    "method_type": "computed",
                }
            },
        }
        mocks["get_chembl_record"].return_value = {"status": "no_evidence"}
        mocks["build_chembl_pharmacodynamics"].return_value = {}
        mocks["_populate_who_from_rxclass"].return_value = (
            {"status": "no_evidence"},
            {"status": "no_evidence"},
        )
        mocks["get_fda_label_by_generic_name"].return_value = {
            "status": "no_evidence"
        }
        mocks["get_retrievable_sections"].return_value = {
            "status": "no_evidence"
        }
        mocks["extract_pubchem_adme"].return_value = {}
        mocks["map_pubchem_to_adme"].return_value = {}
        mocks["build_moa_record"].return_value = (
            {"source_results": {}},
            {},
        )

    def _run_with_dataset(self, identity_type="ingredient"):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        dataset_path = self._dataset_file(temporary_directory.name)

        with self._patch_targets() as mocks:
            self._configure_common_mocks(mocks, identity_type)
            mocks["get_pug_view_record_by_cid"].return_value = (
                self._pug_view_success()
            )
            mocks["attach_logd_observations"].side_effect = (
                lambda record: attach_logd_observations(
                    record, path=dataset_path
                )
            )

            record = aggregator.aggregate_medicine("ibuprofen")
            data = record.to_dict()

        return data, mocks

    def test_active_ingredient_receives_matching_experimental_logd(self):
        data, mocks = self._run_with_dataset("ingredient")

        observations = data["physicochemical_properties"]["logd"]
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["value"], 1.44)
        self.assertEqual(observations[0]["pH"], 7.4)
        self.assertEqual(observations[0]["evidence_type"], "experimental")
        self.assertEqual(observations[0]["source_doi"], "10.5281/zenodo.13208946")
        self.assertEqual(observations[0]["reference_raw"], "1")
        self.assertEqual(
            observations[0]["identity_match"]["match_type"],
            "normalized_name_and_canonical_smiles",
        )
        mocks["attach_logd_observations"].assert_called_once()

        logd_source = next(
            item for item in data["evidence"]["sources"]
            if item["source"] == "Experimental LogD Dataset"
        )
        self.assertEqual(logd_source["status"], "success")

    def test_product_identity_does_not_receive_ingredient_logd(self):
        data, _ = self._run_with_dataset("product_or_brand")

        self.assertEqual(data["profile_type"], "product")
        self.assertEqual(data["physicochemical_properties"]["logd"], [])

        logd_source = next(
            item for item in data["evidence"]["sources"]
            if item["source"] == "Experimental LogD Dataset"
        )
        self.assertEqual(logd_source["status"], "not_applicable")
        self.assertIn("active ingredients", logd_source["message"])

    def test_logd_integration_preserves_existing_xlogp_and_pka(self):
        data, _ = self._run_with_dataset("ingredient")
        properties = data["physicochemical_properties"]

        self.assertEqual(properties["xlogp"], 3.5)
        self.assertEqual(len(properties["pka"]), 1)
        self.assertEqual(properties["pka"][0]["value"], 4.9)
        self.assertEqual(len(properties["logd"]), 1)
        self.assertNotEqual(
            properties["logd"][0]["value"],
            properties["xlogp"],
        )


if __name__ == "__main__":
    unittest.main()