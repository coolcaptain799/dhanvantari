import unittest
from unittest.mock import patch

from engine import dailymed_selector


class TestDailyMedSelectorRetrieval(unittest.TestCase):

    def test_pk_coverage_is_unavailable_only_after_complete_candidate_search(self):
        selected = {"pk_signal": False}
        complete = dailymed_selector._pk_coverage_metadata(
            {
                "candidate_count": 399,
                "single_ingredient_count": 223,
                "retrieved_candidate_count": 223,
            },
            selected,
        )
        self.assertEqual(
            complete["pk_coverage_status"],
            "not_available_in_candidate_set",
        )
        self.assertTrue(complete["candidate_search_complete"])

        partial = dailymed_selector._pk_coverage_metadata(
            {
                "candidate_count": 399,
                "single_ingredient_count": 223,
                "retrieved_candidate_count": 100,
            },
            selected,
        )
        self.assertEqual(partial["pk_coverage_status"], "not_evaluated")
        self.assertFalse(partial["candidate_search_complete"])

    def test_pk_coverage_available_when_selected_label_has_pk_signal(self):
        result = dailymed_selector._pk_coverage_metadata(
            {
                "candidate_count": 25,
                "single_ingredient_count": 25,
                "retrieved_candidate_count": 25,
            },
            {"pk_signal": True},
        )
        self.assertEqual(result["pk_coverage_status"], "available")
        self.assertTrue(result["selected_pk_signal"])

    def test_default_retrieval_reaches_candidates_beyond_old_twenty_limit(self):
        candidates = [
            {
                "setid": f"candidate-{index}",
                "title": "ACETAMINOPHEN TABLET",
                "score": 25,
                "score_reasons": ["generic-name-match", "tablet"],
                "combination_product": False,
            }
            for index in range(1, 26)
        ]

        def fake_retrieve(candidate):
            index = int(candidate["setid"].split("-")[1])
            if index == 21:
                sections = {
                    "status": "success",
                    "sections": [{
                        "title": "Pharmacokinetics",
                        "text": (
                            "Absorption and distribution. "
                            "Bioavailability is reported. "
                            "Elimination half-life is reported."
                        ),
                    }],
                }
            else:
                sections = {
                    "status": "success",
                    "sections": [{
                        "title": "Uses",
                        "text": "Temporary relief of pain and fever.",
                    }],
                }
            return {
                "candidate": candidate,
                "status": "success",
                "label": {"status": "success", "data": "<xml/>"},
                "sections": sections,
                "message": None,
            }

        with patch.object(
            dailymed_selector,
            "get_daily_med_candidates",
            return_value={
                "status": "success",
                "candidates": candidates,
                "candidate_count": len(candidates),
            },
        ), patch.object(
            dailymed_selector,
            "_retrieve_candidate",
            side_effect=fake_retrieve,
        ) as retrieve_mock:
            result = dailymed_selector.get_first_retrievable_label(
                "acetaminophen"
            )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["retrieved_candidate_count"], 25)
        self.assertEqual(retrieve_mock.call_count, 25)
        self.assertEqual(
            result["selected"]["setid"],
            "candidate-21",
        )
        self.assertTrue(result["selected"]["pk_signal"])


if __name__ == "__main__":
    unittest.main()
