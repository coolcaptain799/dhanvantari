"""Runtime checks for importing and serving repository-curated partial profiles."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database.migrate import migrate
from database.profile_repository import get_profile_by_identity
from tools.import_curated_profiles import import_curated_profiles
from webapp.server import _cached_profile_is_fresh


ROOT = Path(__file__).resolve().parent


class CuratedProfileRuntimeTests(unittest.TestCase):
    def test_import_is_idempotent_and_does_not_claim_live_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "curated.sqlite3")
            with patch.dict(os.environ, {"DHANVANTARI_DATABASE_PATH": db_path}, clear=False):
                migrate()
            first = import_curated_profiles(ROOT, db_path=db_path)
            second = import_curated_profiles(ROOT, db_path=db_path)
            self.assertEqual(len(first), 2)
            self.assertEqual(len(second), 2)
            self.assertEqual(
                {item["canonical_name"] for item in first},
                {"acetaminophen", "ibuprofen"},
            )
            self.assertTrue(all(item["profile_status"] == "partial_source_review" for item in first))

            for rxnorm_id in ("161", "5640"):
                with self.subTest(rxnorm_id=rxnorm_id):
                    matches = get_profile_by_identity(
                        profile_type="active_ingredient",
                        ingredient_rxnorm_id=rxnorm_id,
                        db_path=db_path,
                    )
                    self.assertIsNotNone(matches)
                    self.assertEqual(matches["profile"]["profile_status"], "partial_source_review")
                    self.assertEqual(matches["last_verified_at"], None)

    def test_curated_partial_profile_is_cacheable_without_verified_timestamp(self):
        row = {
            "last_verified_at": None,
            "profile": {
                "profile_origin": "repository_curated",
                "profile_status": "partial_source_review",
            },
        }
        self.assertTrue(_cached_profile_is_fresh(row))

    def test_unverified_non_curated_profile_is_not_cacheable(self):
        row = {"last_verified_at": None, "profile": {"profile_status": "complete"}}
        self.assertFalse(_cached_profile_is_fresh(row))


if __name__ == "__main__":
    unittest.main()
