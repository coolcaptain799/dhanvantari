
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock

from engine.aggregator import aggregate_medicine, _add_source
from engine.adme_evidence import ADMEEvidence
from engine.evidence_engine import collect_evidence_records


class TestADMEMultiSourceIntegration(unittest.TestCase):

    def test_source_status_preserves_pk_coverage_metadata(self):
        record = SimpleNamespace(evidence={"sources": []})
        _add_source(
            record,
            "DailyMed",
            {
                "status": "success",
                "pk_coverage_status": "not_available_in_candidate_set",
                "candidate_search_complete": True,
                "candidate_count": 399,
                "single_ingredient_count": 223,
                "retrieved_candidate_count": 223,
            },
        )
        entry = record.evidence["sources"][0]
        self.assertEqual(entry["status"], "success")
        self.assertEqual(
            entry["pk_coverage_status"],
            "not_available_in_candidate_set",
        )
        self.assertTrue(entry["candidate_search_complete"])
        self.assertEqual(entry["retrieved_candidate_count"], 223)

    def test_dailymed_and_pubchem_evidence_coexist(self):

        dailymed_evidence = ADMEEvidence(
            value=90,
            unit="minutes",
            source="DailyMed",
            source_priority=1,
            evidence_type="regulatory_label",
            evidence={"section": "Pharmacokinetics"}
        )

        pubchem_evidence = ADMEEvidence(
            value=90,
            unit="minutes",
            source="PubChem",
            source_priority=2,
            evidence_type="experimental",
            evidence={"source": "PubChem PUG-View"}
        )

        mocks = {
            "resolve_medication_identity": Mock(
                return_value={
                    "status": "success",
                    "name": "Acetaminophen"
                }
            ),
            "get_pubchem_record": Mock(
                return_value={
                    "status": "success",
                    "cid": 1983
                }
            ),
            "get_chembl_record": Mock(
                return_value={"status": "success"}
            ),
            "get_fda_label_by_generic_name": Mock(
                return_value={"status": "success"}
            ),
            "get_retrievable_sections": Mock(
                return_value={
                    "status": "success",
                    "sections": [
                        {
                            "title": "Pharmacokinetics",
                            "text": "Controlled DailyMed PK test data."
                        }
                    ]
                }
            ),
            "get_pug_view_record_by_cid": Mock(
                return_value={
                    "status": "success",
                    "source": "PubChem PUG-View",
                    "record": {"Record": {}}
                }
            ),
            "_populate_identity": Mock(),
            "_populate_pubchem": Mock(),
            "_populate_chembl": Mock(),
            "_populate_fda": Mock(),
            "build_chembl_pharmacodynamics": Mock(
                return_value={}
            ),
            "_populate_pharmacodynamics_targets": Mock(),
            "_populate_who_from_rxclass": Mock(
                return_value=(None, None)
            ),
            "extract_adme_from_sections": Mock(
                return_value={
                    "absorption": {"tmax": 90}
                }
            ),
            "map_dailymed_to_adme": Mock(
                return_value={
                    "absorption": {
                        "tmax": {
                            "value": 90,
                            "unit": "minutes"
                        }
                    },
                    "source": "DailyMed",
                    "status": "success",
                    "pharmacokinetics_source_found": True
                }
            ),
            "map_dailymed_to_evidence": Mock(
                return_value={
                    "absorption.tmax": [dailymed_evidence]
                }
            ),
            "get_pharmacodynamics_from_sections": Mock(
                return_value=None
            ),
            "extract_dailymed_ddi_evidence": Mock(
                return_value=None
            ),
            "extract_pubchem_adme": Mock(
                return_value={
                    "absorption": {"tmax": 90}
                }
            ),
            "map_pubchem_to_adme": Mock(
                return_value={
                    "absorption": {
                        "tmax": {
                            "value": 90,
                            "unit": "minutes"
                        }
                    }
                }
            ),
            "map_pubchem_to_evidence": Mock(
                return_value={
                    "absorption.tmax": [pubchem_evidence]
                }
            ),
            "build_moa_record": Mock(
                return_value=(
                    {"source_results": {}},
                    None
                )
            ),
            "_finalize_evidence_assessment": Mock()
        }

        with patch.multiple(
            "engine.aggregator",
            **mocks
        ):
            record = aggregate_medicine(
                "Acetaminophen"
            )

        pk = record.pharmacology["pharmacokinetics"]

        # 1. Both sources coexist
        stored = pk["evidence"]["absorption.tmax"]

        self.assertEqual(len(stored), 2)

        sources = {
            item["source"]
            for item in stored
        }

        self.assertEqual(
            sources,
            {"DailyMed", "PubChem"}
        )

        # 2. Source priorities remain correct
        priorities = {
            item["source"]: item["source_priority"]
            for item in stored
        }

        self.assertEqual(
            priorities,
            {
                "DailyMed": 1,
                "PubChem": 2
            }
        )

        # 3. Mapped ADME value remains intact
        self.assertEqual(
            pk["absorption"]["tmax"]["value"],
            90
        )

        # 4. Evidence engine discovers both records
        collected = collect_evidence_records(
            record,
            include_paths=True
        )

        matching = [
            (item, path)
            for item, path in collected
            if isinstance(item, dict)
            and item.get("source") in {
                "DailyMed",
                "PubChem"
            }
            and item.get("value") == 90
        ]

        self.assertEqual(len(matching), 2)

        for item, path in matching:
            self.assertEqual(
                path[:3],
                (
                    "pharmacology",
                    "pharmacokinetics",
                    "evidence"
                )
            )

            self.assertEqual(
                path[3],
                "absorption.tmax"
            )

        # 5. PUG-View is retrieved only once
        mocks[
            "get_pug_view_record_by_cid"
        ].assert_called_once_with(1983)


if __name__ == "__main__":
    unittest.main()
