import unittest
from unittest.mock import patch

from APIs.chembl import get_chembl_record, select_molecule_candidate
from engine.pharmacodynamics import _select_therapeutic_molecule


class ChEMBLCandidateSelectionTests(unittest.TestCase):
    def test_exact_preferred_name_beats_earlier_fuzzy_therapeutic_hit(self):
        result = {"status": "success", "results": [
            {"chembl_id": "CHEMBL_WRONG", "preferred_name": "Paracetamol sodium", "therapeutic_flag": True, "molecule_type": "Small molecule"},
            {"chembl_id": "CHEMBL_RIGHT", "preferred_name": "Paracetamol", "therapeutic_flag": True, "molecule_type": "Small molecule"},
        ]}
        selected = select_molecule_candidate(result, "paracetamol")
        self.assertEqual(selected["status"], "success")
        self.assertEqual(selected["molecule"]["chembl_id"], "CHEMBL_RIGHT")

    def test_multiple_therapeutic_candidates_are_ambiguous(self):
        result = {"status": "success", "results": [
            {"chembl_id": "CHEMBL_A", "preferred_name": "Drug A", "therapeutic_flag": True, "molecule_type": "Small molecule"},
            {"chembl_id": "CHEMBL_B", "preferred_name": "Drug B", "therapeutic_flag": True, "molecule_type": "Small molecule"},
        ]}
        selected = select_molecule_candidate(result, "unrelated query")
        self.assertEqual(selected["status"], "ambiguous")
        self.assertEqual(selected["candidate_count"], 2)

    def test_nontherapeutic_first_result_is_not_used_as_fallback(self):
        result = {"status": "success", "results": [
            {"chembl_id": "CHEMBL_A", "preferred_name": "Unrelated", "therapeutic_flag": False, "molecule_type": "Small molecule"},
        ]}
        selected = select_molecule_candidate(result, "requested drug")
        self.assertEqual(selected["status"], "not_found")

    def test_pharmacodynamics_uses_same_conservative_selector(self):
        result = {"status": "success", "results": [
            {"chembl_id": "CHEMBL_A", "preferred_name": "Drug A", "therapeutic_flag": True, "molecule_type": "Small molecule"},
            {"chembl_id": "CHEMBL_B", "preferred_name": "Drug B", "therapeutic_flag": True, "molecule_type": "Small molecule"},
        ]}
        self.assertIsNone(_select_therapeutic_molecule(result, "unknown"))

    @patch("APIs.chembl.search_molecule")
    def test_get_chembl_record_returns_ambiguous_instead_of_wrong_record(self, mock_search):
        mock_search.return_value = {"status": "success", "results": [
            {"chembl_id": "CHEMBL_A", "preferred_name": "Drug A", "therapeutic_flag": True, "molecule_type": "Small molecule"},
            {"chembl_id": "CHEMBL_B", "preferred_name": "Drug B", "therapeutic_flag": True, "molecule_type": "Small molecule"},
        ]}
        result = get_chembl_record("unknown")
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(result["candidate_ids"], ["CHEMBL_A", "CHEMBL_B"])


if __name__ == "__main__":
    unittest.main()
