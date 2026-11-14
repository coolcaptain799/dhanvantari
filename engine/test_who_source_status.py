import unittest
from unittest.mock import patch

from engine.aggregator import _populate_who_from_rxclass


class WHOStatusTests(unittest.TestCase):
    def test_missing_rxnorm_identity_is_not_applicable(self):
        who, rxclass = _populate_who_from_rxclass(None, "drug", {}, {})
        self.assertEqual(who["status"], "not_applicable")
        self.assertIsNone(rxclass)

    @patch("engine.aggregator.get_atc_classes_by_rxcui")
    def test_rxclass_failure_is_preserved_as_error(self, mock_rxclass):
        mock_rxclass.return_value = {"status": "error", "message": "timeout"}
        who, rxclass = _populate_who_from_rxclass(None, "drug", {"rxnorm_id": "123"}, {})
        self.assertEqual(who["status"], "error")
        self.assertEqual(who["message"], "timeout")

    @patch("engine.aggregator.get_atc_classes_by_rxcui")
    def test_no_atc_codes_is_not_found(self, mock_rxclass):
        mock_rxclass.return_value = {"status": "success", "classes": []}
        who, _ = _populate_who_from_rxclass(None, "drug", {"rxnorm_id": "123"}, {})
        self.assertEqual(who["status"], "not_found")

    @patch("engine.aggregator._select_who_from_atc_branch", return_value=None)
    @patch("engine.aggregator.get_atc_classes_by_rxcui")
    def test_no_matching_who_record_is_not_found(self, mock_rxclass, mock_select):
        mock_rxclass.return_value = {
            "status": "success",
            "classes": [{"class_id": "A10BA", "class_type": "ATC1-4"}]
        }
        who, _ = _populate_who_from_rxclass(None, "drug", {"rxnorm_id": "123"}, {})
        self.assertEqual(who["status"], "not_found")
        self.assertEqual(who["atc4_codes_checked"], ["A10BA"])


if __name__ == "__main__":
    unittest.main()
