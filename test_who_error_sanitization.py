"""WHO adapter errors must not expose raw provider exception details."""
import unittest
from unittest.mock import patch

import requests

from APIs.who import _get_html


class WHOErrorSanitizationTests(unittest.TestCase):
    @patch("APIs.who.requests.get")
    def test_request_failure_does_not_expose_url_or_credentials(self, request):
        request.side_effect = requests.ConnectionError(
            "failed https://private.example/path?api-key=secret-value "
            "Bearer top-secret response-body-private"
        )
        result = _get_html("https://atcddd.fhi.no/atc_ddd_index/")
        self.assertEqual(result["status"], "error")
        rendered = str(result)
        for sensitive in (
            "private.example",
            "api-key=secret-value",
            "Bearer top-secret",
            "response-body-private",
        ):
            self.assertNotIn(sensitive, rendered)


if __name__ == "__main__":
    unittest.main()
