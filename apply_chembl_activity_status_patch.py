from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT if (ROOT / "APIs" / "chembl.py").is_file() else ROOT / "medicine_ai"
SOURCE = PROJECT / "APIs" / "chembl.py"
TEST = PROJECT / "engine" / "test_chembl_activity_retrieval_status.py"
BACKUP = SOURCE.with_name(SOURCE.name + ".before_activity_status_patch.bak")

OLD = '''    if activities["status"] != "success":
        activities = {
            "status": "not_available",
            "activities": []
        }'''

NEW = '''    if activities["status"] != "success":
        # Preserve the retrieval failure separately from the overall
        # molecule/mechanism record status. Missing activity data must not
        # be mistaken for a successful search with zero results.
        activities = {
            "status": activities.get("status", "error"),
            "error": activities.get("error"),
            "message": activities.get("message"),
            "activities": [],
            "count": 0,
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": False,
        }'''

OLD_RETURN = '''        "bioactivity_retrieval": {
            "status": activities.get("status", "not_available"),
            "count": activities.get("count", 0),
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": activities.get("may_be_truncated")
        }'''

NEW_RETURN = '''        "bioactivity_retrieval": {
            "status": activities.get("status", "not_available"),
            "error": activities.get("error"),
            "message": activities.get("message"),
            "count": activities.get("count", 0),
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": activities.get("may_be_truncated")
        }'''

TEST_SOURCE = r'''import unittest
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
'''

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}.")
    return text.replace(old, new, 1)


def main():
    if not SOURCE.is_file():
        raise SystemExit(f"ERROR: Source file not found: {SOURCE}")
    if TEST.exists():
        raise SystemExit(f"ERROR: Test already exists: {TEST.name}")
    if BACKUP.exists():
        raise SystemExit(f"ERROR: Backup already exists: {BACKUP.name}")

    original = SOURCE.read_text(encoding="utf-8")
    updated = replace_once(original, OLD, NEW, "activity retrieval failure handling")
    updated = replace_once(updated, OLD_RETURN, NEW_RETURN, "activity retrieval metadata")

    compile(updated, str(SOURCE), "exec")
    compile(TEST_SOURCE, str(TEST), "exec")

    BACKUP.write_bytes(SOURCE.read_bytes())
    try:
        SOURCE.write_text(updated, encoding="utf-8", newline="")
        TEST.write_text(TEST_SOURCE, encoding="utf-8", newline="\n")
    except Exception:
        SOURCE.write_bytes(BACKUP.read_bytes())
        if TEST.exists():
            TEST.unlink()
        raise

    print("SUCCESS: ChEMBL activity retrieval status patch applied.")
    print(f"Backup: {BACKUP.relative_to(PROJECT)}")
    print(f"Test: {TEST.relative_to(PROJECT)}")
    print("Run:")
    print(".venv_verify\\Scripts\\python.exe -m unittest engine.test_chembl_activity_retrieval_status -v")


if __name__ == "__main__":
    main()
