import unittest
from unittest.mock import patch

from engine.clinical_ddi_pair_retrieval import (
    _annotate_exact_duplicate_evidence,
    retrieve_pair_dailymed_evidence,
)
from engine.adme_evidence import create_evidence


class TestPairEvidenceSerialization(unittest.TestCase):
    def test_adme_evidence_is_returned_as_structured_dict(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": False},
        }
        evidence = {
            "status": "success",
            "source": "DailyMed",
            "generic_name": "abrocitinib",
            "sections": [create_evidence("7 DRUG INTERACTIONS", None, "DailyMed", 2, "regulatory_label",
                                         {"section": "7", "set_id": "abc"})],
            "cyp450_interactions": [],
            "individual_interactions": [],
            "class_level_interactions": [],
            "clinical_pk_evidence": [],
        }
        with patch("engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence", return_value=evidence):
            result = retrieve_pair_dailymed_evidence(identities, "abrocitinib", "fluconazole")
        record = result["partners"]["perpetrator"]["sections"][0]
        self.assertIsInstance(record, dict)
        self.assertEqual(record["value"], "7 DRUG INTERACTIONS")
        self.assertEqual(record["evidence"]["set_id"], "abc")

    def test_exact_duplicate_label_statements_are_annotated_not_removed(self):
        a = {"value": "Strong CYP2C19 Inhibitors", "evidence": {
            "section": "7.1", "interaction_category": "Strong CYP2C19 Inhibitors",
            "clinical_impact": "Exposure increases.", "intervention": "Reduce dose."
        }}
        b = {"value": "Strong CYP2C19 Inhibitors", "evidence": {
            "section": "7.1", "interaction_category": "Strong CYP2C19 Inhibitors",
            "clinical_impact": "Exposure increases.", "intervention": "Reduce dose."
        }}
        partner = {"class_level_interactions": [a, b]}
        _annotate_exact_duplicate_evidence(partner)
        self.assertEqual(len(partner["class_level_interactions"]), 2)
        self.assertEqual(a["duplicate_group_id"], b["duplicate_group_id"])
        self.assertEqual(a["duplicate_statement_count"], 2)

    def test_different_statements_are_not_grouped(self):
        a = {"value": "A", "evidence": {"section": "7.1", "clinical_impact": "Increase"}}
        b = {"value": "B", "evidence": {"section": "7.1", "clinical_impact": "Decrease"}}
        partner = {"class_level_interactions": [a, b]}
        _annotate_exact_duplicate_evidence(partner)
        self.assertNotIn("duplicate_group_id", a)
        self.assertNotIn("duplicate_group_id", b)


if __name__ == "__main__":
    unittest.main()
