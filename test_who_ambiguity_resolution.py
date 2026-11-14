import unittest
from unittest.mock import patch

from engine.aggregator import _select_who_from_atc_branch
from database.drug_record import DrugRecord


class WHOAmbiguityResolutionTests(unittest.TestCase):
    def _branch(self):
        return {
            "status": "success",
            "atc_classification": [
                {"code": "A10BA02", "description": "Drug"},
                {"code": "A10BD01", "description": "Drug combinations"},
            ],
        }

    @patch("engine.aggregator.get_who_reference")
    @patch("engine.aggregator.get_who_record_by_atc")
    def test_multiple_exact_who_matches_are_ambiguous_and_not_populated(
        self, mock_branch, mock_reference
    ):
        mock_branch.return_value = self._branch()
        mock_reference.side_effect = [
            {
                "status": "success",
                "medicine_name": "Drug",
                "atc_code": "A10BA02",
                "ddd": [{"value": 1, "unit": "g"}],
                "source_url": "https://example.test/1",
            },
            {
                "status": "success",
                "medicine_name": "Drug",
                "atc_code": "A10BD01",
                "ddd": [{"value": 2, "unit": "g"}],
                "source_url": "https://example.test/2",
            },
        ]
        record = DrugRecord()

        result = _select_who_from_atc_branch(
            record, "Drug", {"name": "Drug"}, {}, ["A10BA"]
        )

        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(result["candidate_count"], 2)
        self.assertEqual(len(result["candidates"]), 2)
        self.assertIsNone(record.classification.get("atc_code"))
        self.assertIsNone(record.classification.get("who_ddd"))

    @patch("engine.aggregator.get_who_reference")
    @patch("engine.aggregator.get_who_record_by_atc")
    def test_single_exact_who_match_is_populated(
        self, mock_branch, mock_reference
    ):
        mock_branch.return_value = {
            "status": "success",
            "atc_classification": [
                {"code": "A10BA02", "description": "Drug"},
            ],
        }
        mock_reference.return_value = {
            "status": "success",
            "medicine_name": "Drug",
            "atc_code": "A10BA02",
            "atc_classification": [{"code": "A10BA02"}],
            "ddd": [{"value": 1, "unit": "g"}],
        }
        record = DrugRecord()

        result = _select_who_from_atc_branch(
            record, "Drug", {"name": "Drug"}, {}, ["A10BA"]
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(record.classification["atc_code"], "A10BA02")
        self.assertEqual(record.classification["who_ddd"], [{"value": 1, "unit": "g"}])


if __name__ == "__main__":
    unittest.main()
