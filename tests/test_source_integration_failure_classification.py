import unittest

from engine.source_integration import build_source_integration_report


class SourceIntegrationFailureClassificationTests(unittest.TestCase):
    def test_sanitized_provider_error_code_and_retryability_are_preserved(self):
        report = build_source_integration_report([
            {
                "source": "PubChem",
                "status": "error",
                "error": "rate_limited",
                "retryable": True,
                "message": "PubChem rate limit reached.",
            },
            {
                "source": "ChEMBL",
                "status": "error",
                "error": "upstream_unavailable",
                "retryable": True,
                "message": "ChEMBL service is temporarily unavailable.",
            },
            {
                "source": "DailyMed",
                "status": "error",
                "error": "http_error",
                "retryable": False,
                "message": "DailyMed returned an HTTP error.",
            },
        ])

        by_source = {item["source"]: item for item in report["sources"]}
        self.assertEqual(by_source["PubChem"]["error"], "rate_limited")
        self.assertIs(by_source["PubChem"]["retryable"], True)
        self.assertEqual(by_source["ChEMBL"]["error"], "upstream_unavailable")
        self.assertIs(by_source["ChEMBL"]["retryable"], True)
        self.assertEqual(by_source["DailyMed"]["error"], "http_error")
        self.assertIs(by_source["DailyMed"]["retryable"], False)
        self.assertEqual(report["error_count"], 3)

    def test_legacy_source_entries_remain_compatible(self):
        report = build_source_integration_report([
            {"source": "openFDA", "status": "success"},
            {"source": "WHO ATC/DDD Index", "status": "error"},
        ])

        self.assertEqual(report["retrieved_count"], 1)
        self.assertEqual(report["error_count"], 1)
        self.assertIsNone(report["sources"][0]["error"])
        self.assertIsNone(report["sources"][0]["retryable"])


if __name__ == "__main__":
    unittest.main()
