import unittest
from unittest.mock import patch

from engine.clinical_ddi_retrieval import retrieve_dailymed_ddi_evidence


class TestDailyMedClinicalDDIRetrieval(unittest.TestCase):
    @patch("engine.clinical_ddi_retrieval.extract_dailymed_ddi_evidence")
    @patch("engine.clinical_ddi_retrieval._retrieve_candidate")
    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_retrieves_only_validated_single_ingredient_label(self, candidates, retrieve, extract):
        candidates.return_value = {"status": "success", "candidates": [
            {"setid": "SET-1", "title": "ABROCITINIB", "combination_product": False}
        ]}
        retrieve.return_value = {
            "status": "success",
            "candidate": {"setid": "SET-1", "title": "ABROCITINIB", "ingredient_validation": "single_ingredient", "active_ingredients": ["abrocitinib"]},
            "label": {"status": "success", "data": "<xml/>", "label_metadata": {"set_id": "SET-1"}, "source_url": "https://example.test/SET-1"},
            "sections": {"status": "success", "sections": [{"title": "7 Drug Interactions", "text": "Label text"}]},
        }
        extract.return_value = {
            "status": "success", "section_count": 1,
            "sections": ["section-evidence"], "cyp450_interactions": [],
            "individual_interactions": ["interaction-evidence"],
            "class_level_interactions": [],
        }
        result = retrieve_dailymed_ddi_evidence("abrocitinib")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["labels_used"], 1)
        self.assertEqual(result["individual_interactions"], ["interaction-evidence"])
        self.assertEqual(result["label_results"][0]["setid"], "SET-1")
        extract.assert_called_once()

    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_empty_name_is_rejected_without_network_search(self, candidates):
        result = retrieve_dailymed_ddi_evidence("  ")
        self.assertEqual(result["status"], "error")
        candidates.assert_not_called()

    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_search_failure_is_reported(self, candidates):
        candidates.return_value = {"status": "error", "message": "offline"}
        result = retrieve_dailymed_ddi_evidence("abrocitinib")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["message"], "offline")

    @patch("engine.clinical_ddi_retrieval._retrieve_candidate")
    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_no_validated_labels_does_not_claim_no_interaction(self, candidates, retrieve):
        candidates.return_value = {"status": "success", "candidates": [
            {"setid": "SET-2", "title": "ABROCITINIB", "combination_product": False}
        ]}
        retrieve.return_value = {"status": "combination_product", "message": "not single ingredient", "candidate": {"ingredient_validation": "combination_product"}}
        result = retrieve_dailymed_ddi_evidence("abrocitinib")
        self.assertEqual(result["status"], "no_validated_label")
        self.assertEqual(result["evidence_count"], 0)

    @patch("engine.clinical_ddi_retrieval.extract_dailymed_ddi_evidence")
    @patch("engine.clinical_ddi_retrieval._retrieve_candidate")
    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_empty_label_evidence_is_not_reported_as_interaction(self, candidates, retrieve, extract):
        candidates.return_value = {"status": "success", "candidates": [
            {"setid": "SET-3", "title": "FLUCONAZOLE", "combination_product": False}
        ]}
        retrieve.return_value = {
            "status": "success", "candidate": {"setid": "SET-3", "ingredient_validation": "single_ingredient"},
            "label": {"status": "success", "data": "<xml/>"},
            "sections": {"status": "success", "sections": []},
        }
        extract.return_value = {"status": "no_evidence", "section_count": 0, "sections": [], "cyp450_interactions": [], "individual_interactions": [], "class_level_interactions": []}
        result = retrieve_dailymed_ddi_evidence("fluconazole")
        self.assertEqual(result["status"], "no_ddi_evidence")
        self.assertEqual(result["evidence_count"], 0)


if __name__ == "__main__":
    unittest.main()
