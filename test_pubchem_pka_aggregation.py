"""End-to-end tests for PubChem pKa integration in aggregate_medicine().

External data providers are mocked so these tests verify Dhanvantari's own
aggregation wiring deterministically, without depending on network availability.
"""

import unittest
from unittest.mock import DEFAULT, patch

import engine.aggregator as aggregator


class PubChemPkaAggregationTests(unittest.TestCase):
    @staticmethod
    def _pug_view_success():
        reference = {
            "ReferenceNumber": 84,
            "SourceName": "Hazardous Substances Data Bank (HSDB)",
            "SourceID": "3001",
            "Name": "ACETAMINOPHEN",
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
                                                        {"String": "pKa = 9.38"}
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
        # Patch unrelated providers and enrichment layers. Keep the actual
        # pKa extractor and pKa storage helper unpatched: they are under test.
        names = (
            "resolve_medication_identity",
            "_populate_identity",
            "get_pubchem_record",
            "_populate_pubchem",
            "_populate_pubchem_physicochemical",
            "get_chembl_record",
            "_populate_chembl",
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
        )
        return patch.multiple(
            aggregator,
            **{name: DEFAULT for name in names},
        )

    @staticmethod
    def _configure_common_mocks(mocks):
        mocks["resolve_medication_identity"].return_value = {
            "status": "success",
            "type": "ingredient",
            "name": "acetaminophen",
            "resolution_scope": "direct_ingredient",
        }
        mocks["get_pubchem_record"].return_value = {
            "status": "success",
            "cid": 1983,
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

    def test_successful_pug_view_response_reaches_final_drug_record(self):
        with self._patch_targets() as mocks:
            self._configure_common_mocks(mocks)
            mocks["get_pug_view_record_by_cid"].return_value = (
                self._pug_view_success()
            )

            record = aggregator.aggregate_medicine("acetaminophen")
            data = record.to_dict()

        observations = data["physicochemical_properties"]["pka"]
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["value"], 9.38)
        self.assertEqual(observations[0]["source"], "PubChem PUG-View")
        self.assertEqual(
            observations[0]["source_section_heading"],
            "Dissociation Constants",
        )
        self.assertEqual(observations[0]["reference_numbers"], [84])
        self.assertEqual(
            observations[0]["source_database"],
            "Hazardous Substances Data Bank (HSDB)",
        )
        mocks["extract_pubchem_adme"].assert_called_once()

    def test_non_successful_pug_view_response_does_not_run_pka_extractor(self):
        with self._patch_targets() as mocks:
            self._configure_common_mocks(mocks)
            mocks["get_pug_view_record_by_cid"].return_value = {
                "status": "error",
                "source": "PubChem PUG-View",
                "record": {},
            }

            record = aggregator.aggregate_medicine("acetaminophen")
            data = record.to_dict()

        self.assertEqual(data["physicochemical_properties"]["pka"], [])
        mocks["extract_pubchem_adme"].assert_not_called()


if __name__ == "__main__":
    unittest.main()