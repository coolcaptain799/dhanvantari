"""DailyMed adapter errors must not expose raw URLs or secrets."""
import unittest
from unittest.mock import patch

from APIs import dailymed


class DailyMedErrorSanitizationTests(unittest.TestCase):
    def test_rxcui_search_error_is_sanitized(self):
        with patch.object(dailymed, "_get_json", side_effect=RuntimeError(
            "https://private.example/path?api-key=secret-value Bearer top-secret"
        )):
            result = dailymed.search_dailymed_by_rxcui("123")
        self.assertEqual(result["status"], "error")
        rendered = str(result)
        self.assertNotIn("private.example", rendered)
        self.assertNotIn("secret-value", rendered)
        self.assertNotIn("top-secret", rendered)

    def test_set_version_error_is_sanitized(self):
        with patch.object(dailymed, "_get_json", side_effect=RuntimeError(
            "response-body-private https://private.example/data"
        )):
            result = dailymed.get_dailymed_set_versions("set-123")
        self.assertEqual(result["status"], "error")
        self.assertNotIn("response-body-private", str(result))
        self.assertNotIn("private.example", str(result))


if __name__ == "__main__":
    unittest.main()
