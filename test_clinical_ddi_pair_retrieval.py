import unittest
from unittest.mock import patch

from engine.clinical_ddi_pair_retrieval import retrieve_pair_dailymed_evidence


class TestPairDailyMedRetrieval(unittest.TestCase):
    def test_retrieves_each_identity_eligible_partner_separately(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": True},
        }
        result_record = {"status": "success", "evidence_count": 2}
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            return_value=result_record,
        ) as retrieve:
            result = retrieve_pair_dailymed_evidence(identities, "abrocitinib", "fluconazole")
        self.assertEqual(retrieve.call_count, 2)
        self.assertEqual(result["status"], "retrieved_for_review")
        self.assertEqual(result["partners"]["perpetrator"], result_record)
        self.assertEqual(result["partners"]["affected"], result_record)

    def test_identity_ineligible_partner_is_not_queried(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": False},
            "affected": {"ddi_identity_eligible": True},
        }
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            return_value={"status": "no_ddi_evidence"},
        ) as retrieve:
            result = retrieve_pair_dailymed_evidence(identities, "drug-a", "drug-b")
        self.assertEqual(retrieve.call_count, 1)
        self.assertEqual(result["partners"]["perpetrator"]["status"], "blocked_by_identity_gate")
        self.assertEqual(result["status"], "partially_blocked_by_identity")

    def test_empty_label_evidence_is_not_a_negative_interaction_finding(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": True},
        }
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            return_value={"status": "no_ddi_evidence", "evidence_count": 0},
        ):
            result = retrieve_pair_dailymed_evidence(identities, "drug-a", "drug-b")
        self.assertEqual(result["status"], "retrieved_for_review")
        self.assertEqual(result["interpretation_status"], "pairwise_interpretation_pending")

    def test_source_failure_is_preserved_per_partner(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": True},
        }
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            side_effect=[RuntimeError("temporary failure"), {"status": "success"}],
        ):
            result = retrieve_pair_dailymed_evidence(identities, "drug-a", "drug-b")
        self.assertEqual(result["partners"]["perpetrator"]["status"], "source_error")
        self.assertEqual(result["status"], "partially_retrieved")

    def test_pairwise_interaction_is_never_inferred(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": True},
        }
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            return_value={"status": "success", "individual_interactions": [{"x": "y"}]},
        ):
            result = retrieve_pair_dailymed_evidence(identities, "drug-a", "drug-b")
        self.assertEqual(result["interpretation_status"], "pairwise_interpretation_pending")
        self.assertIn("does not by itself establish", result["interpretation_policy"])


if __name__ == "__main__":
    unittest.main()
