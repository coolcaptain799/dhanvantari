"""Concurrency contract tests for independent provider retrieval."""

import threading
import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _parallel_safe_calls


class ParallelSourceRetrievalTests(unittest.TestCase):
    def test_independent_calls_overlap_and_record_status_timings(self):
        barrier = threading.Barrier(4, timeout=3)

        def provider(status):
            barrier.wait()
            return {"status": status, "payload": status}

        record = DrugRecord()
        results = _parallel_safe_calls(
            record,
            {
                "PubChem": (provider, ("success",), {}),
                "ChEMBL": (provider, ("no_evidence",), {}),
                "openFDA": (provider, ("timeout",), {}),
                "DailyMed": (provider, ("success",), {}),
            },
        )

        self.assertEqual(results["PubChem"]["status"], "success")
        self.assertEqual(results["ChEMBL"]["status"], "no_evidence")
        self.assertEqual(results["openFDA"]["status"], "timeout")
        self.assertEqual(results["DailyMed"]["status"], "success")

        timings = record.evidence["performance"]["source_timings"]
        self.assertEqual(
            {name: timings[name]["status"] for name in results},
            {
                "PubChem": "success",
                "ChEMBL": "no_evidence",
                "openFDA": "timeout",
                "DailyMed": "success",
            },
        )
        self.assertTrue(all(timings[name]["duration_seconds"] >= 0 for name in results))

    def test_provider_exception_is_sanitized_without_losing_other_results(self):
        def failing_provider():
            raise TimeoutError("private provider detail")

        def successful_provider():
            return {"status": "success"}

        record = DrugRecord()
        results = _parallel_safe_calls(
            record,
            {
                "failed": (failing_provider, (), {}),
                "successful": (successful_provider, (), {}),
            },
        )

        self.assertIn(results["failed"]["status"], {"timeout", "error"})
        self.assertEqual(results["successful"]["status"], "success")
        self.assertNotIn("private provider detail", str(results["failed"]))


if __name__ == "__main__":
    unittest.main()
