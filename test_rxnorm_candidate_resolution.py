import unittest
from unittest.mock import patch

from APIs.rxnorm import search_medicine
from engine.normalizer import normalize_medicine


class RxNormCandidateResolutionTests(unittest.TestCase):
    @patch("APIs.rxnorm.get_medicine_name")
    @patch("APIs.rxnorm._get_json")
    def test_single_candidate_is_preserved(self, mock_get_json, mock_name):
        mock_get_json.return_value = {"idGroup": {"rxnormId": ["161"]}}
        mock_name.return_value = "acetaminophen"
        result = search_medicine("acetaminophen")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["rxnorm_id"], "161")

    @patch("APIs.rxnorm.get_medicine_name")
    @patch("APIs.rxnorm._get_json")
    def test_unique_exact_official_name_match_is_selected(self, mock_get_json, mock_name):
        mock_get_json.return_value = {"idGroup": {"rxnormId": ["100", "200"]}}
        mock_name.side_effect = lambda rxcui: {"100": "Drug A salt", "200": "Drug A"}[rxcui]
        result = search_medicine("Drug A")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["rxnorm_id"], "200")
        self.assertEqual(result["resolution_method"], "unique_exact_official_name_match")

    @patch("APIs.rxnorm.get_medicine_name")
    @patch("APIs.rxnorm._get_json")
    def test_multiple_candidates_without_exact_match_are_ambiguous(self, mock_get_json, mock_name):
        mock_get_json.return_value = {"idGroup": {"rxnormId": ["100", "200"]}}
        mock_name.side_effect = lambda rxcui: {"100": "Drug A salt", "200": "Drug A 10 MG"}[rxcui]
        result = search_medicine("Drug A")
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(result["candidate_count"], 2)
        self.assertNotIn("rxnorm_id", result)

    @patch("APIs.rxnorm.get_medicine_name")
    @patch("APIs.rxnorm._get_json")
    def test_duplicate_exact_names_are_ambiguous(self, mock_get_json, mock_name):
        mock_get_json.return_value = {"idGroup": {"rxnormId": ["100", "200"]}}
        mock_name.return_value = "Drug A"
        result = search_medicine("Drug A")
        self.assertEqual(result["status"], "ambiguous")

    @patch("APIs.rxnorm.get_medicine_name")
    @patch("APIs.rxnorm._get_json")
    def test_normalizer_propagates_ambiguity(self, mock_get_json, mock_name):
        mock_get_json.return_value = {"idGroup": {"rxnormId": ["100", "200"]}}
        mock_name.side_effect = lambda rxcui: {"100": "Drug A salt", "200": "Drug A 10 MG"}[rxcui]
        result = normalize_medicine("Drug A")
        self.assertEqual(result["status"], "ambiguous")
        self.assertNotIn("rxnorm_id", result)


if __name__ == "__main__":
    unittest.main()
