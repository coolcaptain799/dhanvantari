"""DailyMed adapter errors must not expose raw provider exception details."""
import unittest
from unittest.mock import Mock, patch

from APIs.dailymed import get_spl_version_history, get_spls_by_rxcui


SENSITIVE = (
    "private.example",
    "api-key=secret-value",
    "Bearer top-secret",
    "response-body-private",
)


class DailyMedErrorSanitizationTests(unittest.TestCase):
    def assert_sanitized(self, result):
        self.assertEqual(result["status"], "error")
        rendered = str(result)
        for value in SENSITIVE:
            self.assertNotIn(value, rendered)

    @patch("APIs.dailymed._get_json")
    def test_rxcui_search_failure_is_sanitized(self, request):
        request.side_effect = RuntimeError(
            "request failed https://private.example/path?api-key=secret-value "
            "Bearer top-secret response-body-private"
        )
        self.assert_sanitized(get_spls_by_rxcui("123"))

    @patch("APIs.dailymed.requests.get")
    def test_version_history_failure_is_sanitized(self, request):
        response = Mock()
        response.raise_for_status.side_effect = RuntimeError(
            "request failed https://private.example/path?api-key=secret-value "
            "Bearer top-secret response-body-private"
        )
        request.return_value = response
        self.assert_sanitized(get_spl_version_history("set-123"))


if __name__ == "__main__":
    unittest.main()
