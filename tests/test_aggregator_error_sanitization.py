import unittest
from unittest.mock import Mock

from engine.aggregator import _safe_call


class AggregatorErrorSanitizationTests(unittest.TestCase):
    def test_unexpected_exception_does_not_expose_private_details(self):
        secret_details = (
            "https://private.example/api?api_key=TOPSECRET "
            "Bearer PRIVATE_TOKEN response-body=CONFIDENTIAL"
        )
        result = _safe_call(Mock(side_effect=RuntimeError(secret_details)))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"], "provider_error")
        self.assertIn("Dhanvantari source operation request failed.", result["message"])
        self.assertNotIn("TOPSECRET", str(result))
        self.assertNotIn("PRIVATE_TOKEN", str(result))
        self.assertNotIn("CONFIDENTIAL", str(result))
        self.assertNotIn("private.example", str(result))

    def test_timeout_is_sanitized_and_retryable(self):
        result = _safe_call(Mock(side_effect=TimeoutError("secret timeout URL")))

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"], "timeout")
        self.assertTrue(result["retryable"])
        self.assertNotIn("secret timeout URL", str(result))

    def test_not_found_status_is_preserved_without_http_details(self):
        import urllib.error

        error = urllib.error.HTTPError(
            "https://private.example/secret", 404, "private response",
            {}, None
        )
        result = _safe_call(Mock(side_effect=error))

        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["error"], "not_found")
        self.assertNotIn("private.example", str(result))
        self.assertNotIn("private response", str(result))


if __name__ == "__main__":
    unittest.main()
