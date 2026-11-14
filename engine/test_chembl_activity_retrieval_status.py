import unittest
from unittest.mock import patch

from APIs.chembl import get_pharmacology_record


class ChEMBLActivityRetrievalStatusTests(unittest.TestCase):
    @patch("APIs.chembl.get_bioactivities")
    @patch("APIs.chembl.get_mechanisms")
    @patch("APIs.chembl.get_molecule")
    def test_activity_api_error_is_preserved_in_retrieval_metadata(
        self, mock_molecule, mock_mechanisms, mock_activities
    ):
        mock_molecule.return_value = {
            "status": "success",
            "chembl_id": "CHEMBL_TEST",
        }
        mock_mechanisms.return_value = {
            "status": "success",
            "mechanisms": [],
        }
        mock_activities.return_value = {
            "status": "error",
            "error": "timeout",
            "message": "ChEMBL request timed out.",
        }

        result = get_pharmacology_record("CHEMBL_TEST")

        self.assertEqual(result["status"], "success")
        retrieval = result["bioactivity_retrieval"]
        self.assertEqual(retrieval["status"], "error")
        self.assertEqual(retrieval["error"], "timeout")
        self.assertEqual(retrieval["message"], "ChEMBL request timed out.")
        self.assertEqual(retrieval["count"], 0)
        self.assertEqual(result["bioactivities"], [])

    @patch("APIs.chembl.get_bioactivities")
    @patch("APIs.chembl.get_mechanisms")
    @patch("APIs.chembl.get_molecule")
    def test_successful_empty_activity_result_remains_distinct_from_error(
        self, mock_molecule, mock_mechanisms, mock_activities
    ):
        mock_molecule.return_value = {
            "status": "success",
            "chembl_id": "CHEMBL_TEST",
        }
        mock_mechanisms.return_value = {
            "status": "success",
            "mechanisms": [],
        }
        mock_activities.return_value = {
            "status": "success",
            "activities": [],
            "count": 0,
            "requested_limit": 10,
            "may_be_truncated": False,
        }

        result = get_pharmacology_record("CHEMBL_TEST")
        retrieval = result["bioactivity_retrieval"]

        self.assertEqual(retrieval["status"], "success")
        self.assertIsNone(retrieval["error"])
        self.assertEqual(retrieval["count"], 0)


if __name__ == "__main__":
    unittest.main()
