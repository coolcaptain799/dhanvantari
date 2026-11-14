import unittest

from validate_dhanvantari_end_to_end import (
    dailymed_pk_coverage_exhaustively_unavailable,
)


class TestDailyMedCoveragePolicy(unittest.TestCase):
    def test_exhaustive_no_pk_is_a_coverage_limit(self):
        self.assertTrue(
            dailymed_pk_coverage_exhaustively_unavailable(
                {
                    "status": "success",
                    "pk_coverage_status": "not_available_in_candidate_set",
                    "candidate_search_complete": True,
                }
            )
        )

    def test_partial_search_does_not_claim_pk_unavailable(self):
        self.assertFalse(
            dailymed_pk_coverage_exhaustively_unavailable(
                {
                    "status": "success",
                    "pk_coverage_status": "not_evaluated",
                    "candidate_search_complete": False,
                }
            )
        )

    def test_failed_retrieval_does_not_claim_pk_unavailable(self):
        self.assertFalse(
            dailymed_pk_coverage_exhaustively_unavailable(
                {
                    "status": "error",
                    "pk_coverage_status": "not_available_in_candidate_set",
                    "candidate_search_complete": True,
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
