import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from APIs.dailymed import extract_spl_sections
from engine.aggregator import aggregate_medicine


class DailyMedReciprocalPKEndToEndTests(unittest.TestCase):
    def test_abrocitinib_reciprocal_pk_reaches_final_aggregate_report(self):
        project_root = Path(__file__).resolve().parents[1]
        xml = (project_root / "dailymed_abrocitinib_spl.xml").read_text(
            encoding="utf-8"
        )
        root = ET.fromstring(xml)
        ns = {"h": "urn:hl7-org:v3"}
        set_id = root.find("h:setId", ns).attrib["root"]
        spl_version = root.find("h:versionNumber", ns).attrib["value"]

        extracted = extract_spl_sections({"status": "success", "data": xml})
        self.assertEqual(extracted["status"], "success")
        dailymed_result = {
            "status": "success",
            "sections": extracted["sections"],
            "raw_xml": xml,
            "selected_setid": set_id,
            "label_metadata": {"spl_version": spl_version},
        }
        identity = {
            "status": "success",
            "name": "abrocitinib",
            "rxnorm_id": None,
            "synonyms": [],
            "brand_names": [],
        }
        no_evidence = {"status": "no_evidence"}

        # Exercise the real aggregate_medicine() path and real DailyMed SPL;
        # isolate unrelated external providers to keep the test deterministic.
        with patch(
            "engine.aggregator.resolve_medication_identity",
            return_value=identity,
        ), patch(
            "engine.aggregator.get_pubchem_record",
            return_value=no_evidence,
        ), patch(
            "engine.aggregator.get_chembl_record",
            return_value=no_evidence,
        ), patch(
            "engine.aggregator._populate_who_from_rxclass",
            return_value=(no_evidence, no_evidence),
        ), patch(
            "engine.aggregator.get_fda_label_by_generic_name",
            return_value=no_evidence,
        ), patch(
            "engine.aggregator.get_retrievable_sections",
            return_value=dailymed_result,
        ):
            record = aggregate_medicine("abrocitinib")

        report = record.evidence["assessment"]
        reciprocal = [
            item for item in record.interactions["drug_drug"]
            if isinstance(item, dict)
            and isinstance(item.get("evidence"), dict)
            and item["evidence"].get("perpetrator_drug") == "abrocitinib"
        ]
        normalized_reciprocal = [
            fact for fact in report["normalized_facts"]["facts"]
            if (fact.get("fact_id") or "").startswith(
                "ddi_pk_exposure_ratio:"
            )
        ]

        self.assertEqual(record.identity["generic_name"], "abrocitinib")
        self.assertEqual(len(reciprocal), 18)
        self.assertEqual(len(normalized_reciprocal), 18)
        self.assertEqual(report["status"], "success")
        self.assertEqual(
            report["evidence"]["by_domain"]["drug_drug_interactions"],
            25,
        )
        self.assertTrue(
            all(fact["normalization_status"] == "normalized_structured"
                for fact in normalized_reciprocal)
        )
        self.assertTrue(
            all(fact["source_reference"]["set_id"] == set_id
                for fact in normalized_reciprocal)
        )
        self.assertTrue(
            all(fact["source_reference"]["spl_version"] == spl_version
                for fact in normalized_reciprocal)
        )
        self.assertEqual(
            next(
                source["status"]
                for source in report["source_retrieval"]["sources"]
                if source["source"] == "DailyMed"
            ),
            "success",
        )


if __name__ == "__main__":
    unittest.main()
