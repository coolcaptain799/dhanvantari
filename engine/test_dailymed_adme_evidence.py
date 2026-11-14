import unittest
from unittest.mock import patch

from database.drug_record import DrugRecord
from engine.adme_evidence import ADMEEvidence
from engine.aggregator import _populate_dailymed, _normalize_interaction_evidence_record
from engine.dailymed_mapper import map_dailymed_to_evidence
from engine.evidence_engine import collect_evidence_records


class TestDailyMedADMEEvidenceIntegration(unittest.TestCase):

    def test_interaction_evidence_dataclass_is_normalized_to_json_object(self):
        evidence_item = ADMEEvidence(
            value="7 DRUG INTERACTIONS", unit=None, source="DailyMed",
            source_priority=2, evidence_type="regulatory_label",
            evidence={"section": "7 DRUG INTERACTIONS", "set_id": "test-set"},
        )
        normalized = _normalize_interaction_evidence_record(evidence_item)
        self.assertIsInstance(normalized, dict)
        self.assertEqual(normalized["value"], "7 DRUG INTERACTIONS")
        self.assertEqual(normalized["source"], "DailyMed")
        self.assertEqual(normalized["evidence"]["set_id"], "test-set")

    def test_invalid_interaction_evidence_is_not_stringified(self):
        self.assertIsNone(_normalize_interaction_evidence_record(object()))

    def test_dailymed_evidence_storage_and_collection(self):

        record = DrugRecord()

        extracted_adme = {
            "absorption": {
                "tmax": "90 minutes"
            }
        }

        mapped_adme = {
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

        evidence_item = ADMEEvidence(
            value=90,
            unit="minutes",
            source="DailyMed",
            source_priority=1,
            evidence_type="regulatory_label",
            evidence={
                "section": "Pharmacokinetics"
            }
        )

        mapped_evidence = {
            "absorption.tmax": [
                evidence_item
            ]
        }

        sections_result = {
            "status": "success",
            "sections": [
                {
                    "title": "Pharmacokinetics",
                    "text": "Controlled test pharmacokinetic data."
                }
            ]
        }

        with patch(
            "engine.aggregator.extract_adme_from_sections",
            return_value=extracted_adme
        ) as extract_mock, patch(
            "engine.aggregator.map_dailymed_to_adme",
            return_value=mapped_adme
        ) as adme_mapper_mock, patch(
            "engine.aggregator.map_dailymed_to_evidence",
            return_value=mapped_evidence
        ) as evidence_mapper_mock, patch(
            "engine.aggregator.get_pharmacodynamics_from_sections",
            return_value=None
        ), patch(
            "engine.aggregator.extract_dailymed_ddi_evidence",
            return_value=None
        ):

            # First integration pass
            _populate_dailymed(
                record,
                sections_result
            )

            # Second pass verifies duplicate prevention
            _populate_dailymed(
                record,
                sections_result
            )

        pk = record.pharmacology["pharmacokinetics"]

        # 1. Original mapped ADME value is preserved
        self.assertEqual(
            pk["absorption"]["tmax"]["value"],
            90
        )

        # 2. DailyMed evidence is stored
        self.assertIn(
            "evidence",
            pk
        )

        self.assertIn(
            "absorption.tmax",
            pk["evidence"]
        )

        stored_items = pk["evidence"]["absorption.tmax"]

        # 3. Duplicate evidence is prevented
        self.assertEqual(
            len(stored_items),
            1
        )

        self.assertEqual(
            stored_items[0]["source"],
            "DailyMed"
        )

        self.assertEqual(
            stored_items[0]["evidence_type"],
            "regulatory_label"
        )

        # 4. Evidence engine discovers the stored record
        collected = collect_evidence_records(
            record,
            include_paths=True
        )

        matching_records = [
            (item, path)
            for item, path in collected
            if isinstance(item, dict)
            and item.get("source") == "DailyMed"
            and item.get("value") == 90
        ]

        self.assertEqual(
            len(matching_records),
            1
        )

        item, path = matching_records[0]

        # 5. Verify correct structural domain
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

        # 6. Verify integration functions were called twice
        self.assertEqual(
            extract_mock.call_count,
            2
        )

        self.assertEqual(
            adme_mapper_mock.call_count,
            2
        )

        self.assertEqual(
            evidence_mapper_mock.call_count,
            2
        )

    def test_generic_cyp450_sentence_does_not_support_specific_cyp(self):
        adme = {
            "metabolism": {
                "metabolizing_enzymes": [
                    "cytochrome P450",
                    "CYP2C19"
                ]
            }
        }

        sections = [
            {
                "title": "Pharmacokinetics",
                "text": (
                    "Omeprazole is extensively metabolized by the "
                    "cytochrome P450 (CYP) enzyme system."
                )
            }
        ]

        evidence = map_dailymed_to_evidence(adme, sections)
        enzyme_records = evidence["metabolism.metabolizing_enzymes"]

        # Generic CYP450 is supported by the sentence.
        generic_records = [
            item for item in enzyme_records
            if item.value == "cytochrome P450"
        ]
        self.assertEqual(len(generic_records), 1)
        self.assertIn("cytochrome p450", generic_records[0].evidence.lower())

        # CYP2C19 must not inherit generic CYP450 evidence.
        specific_records = [
            item for item in enzyme_records
            if item.value == "CYP2C19"
        ]
        self.assertEqual(specific_records, [])

    def test_explicit_cyp_sentence_supports_specific_cyp_separately(self):
        adme = {
            "metabolism": {
                "metabolizing_enzymes": [
                    "cytochrome P450",
                    "CYP2C19"
                ]
            }
        }

        sections = [
            {
                "title": "Pharmacokinetics",
                "text": (
                    "Omeprazole is extensively metabolized by the "
                    "cytochrome P450 enzyme system. "
                    "CYP2C19 is involved in omeprazole metabolism."
                )
            }
        ]

        evidence = map_dailymed_to_evidence(adme, sections)
        enzyme_records = evidence["metabolism.metabolizing_enzymes"]

        generic_records = [
            item for item in enzyme_records
            if item.value == "cytochrome P450"
        ]
        specific_records = [
            item for item in enzyme_records
            if item.value == "CYP2C19"
        ]

        self.assertEqual(len(generic_records), 1)
        self.assertEqual(len(specific_records), 1)

        self.assertIn(
            "cytochrome p450",
            generic_records[0].evidence.lower()
        )
        self.assertIn(
            "cyp2c19",
            specific_records[0].evidence.lower()
        )

        # The CYP2C19 evidence must be its own supporting sentence,
        # not the generic CYP450 sentence.
        self.assertNotIn(
            "extensively metabolized by the cytochrome p450",
            specific_records[0].evidence.lower()
        )


if __name__ == "__main__":
    unittest.main()
