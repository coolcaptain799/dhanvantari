"""PubChem adapter errors must not expose raw provider exception details."""
import unittest
from unittest.mock import patch

from APIs.pubchem import get_properties_by_cid, get_synonyms_by_cid


class PubChemAdapterErrorSanitizationTests(unittest.TestCase):
    def assert_sanitized(self, result):
        self.assertEqual(result["status"], "error")
        rendered = str(result)
        for sensitive in (
            "private.example",
            "api-key=secret-value",
            "Bearer top-secret",
            "response-body-private",
        ):
            self.assertNotIn(sensitive, rendered)

    @patch("APIs.pubchem._get_json")
    def test_synonym_failure_is_sanitized(self, request):
        request.side_effect = RuntimeError(
            "request failed https://private.example/path?api-key=secret-value "
            "Bearer top-secret response-body-private"
        )
        self.assert_sanitized(get_synonyms_by_cid(1983))

    @patch("APIs.pubchem._get_json")
    def test_property_failure_is_sanitized(self, request):
        request.side_effect = RuntimeError(
            "request failed https://private.example/path?api-key=secret-value "
            "Bearer top-secret response-body-private"
        )
        self.assert_sanitized(get_properties_by_cid(1983))


if __name__ == "__main__":
    unittest.main()
