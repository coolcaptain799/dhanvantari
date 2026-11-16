import unittest

from tools.smoke_test_deployment import (
    DeploymentSmokeTest,
    cookie_security_gaps,
    validate_base_url,
)


class DeploymentSmokeUtilityTests(unittest.TestCase):
    def test_only_https_origin_is_accepted_for_public_smoke_tests(self):
        self.assertEqual(
            validate_base_url("https://dhanvantari.example/"),
            "https://dhanvantari.example",
        )
        with self.assertRaises(ValueError):
            validate_base_url("http://dhanvantari.example")
        with self.assertRaises(ValueError):
            validate_base_url("https://user:password@dhanvantari.example")
        with self.assertRaises(ValueError):
            validate_base_url("https://dhanvantari.example/admin")

    def test_http_is_permitted_only_when_explicitly_enabled_for_local_testing(self):
        self.assertEqual(
            validate_base_url("http://127.0.0.1:8000", allow_http=True),
            "http://127.0.0.1:8000",
        )

    def test_secure_cookie_policy_checks_all_required_attributes(self):
        cookie = "dhanvantari_session=redacted; Path=/; HttpOnly; SameSite=Strict; Secure"
        self.assertEqual(cookie_security_gaps(cookie), [])
        self.assertEqual(
            cookie_security_gaps("session=redacted; HttpOnly"),
            ["samesite=strict", "secure"],
        )

    def test_smoke_runner_accepts_http_only_when_explicitly_enabled(self):
        smoke = DeploymentSmokeTest("http://127.0.0.1:8000", allow_http=True)
        self.assertTrue(smoke.allow_http)
        self.assertEqual(smoke.base_url, "http://127.0.0.1:8000")

    def test_smoke_test_never_echoes_password_in_its_result_state(self):
        secret = "a-very-private-smoke-password"
        smoke = DeploymentSmokeTest("https://dhanvantari.example", password=secret)
        self.assertNotIn(secret, repr(smoke.results))
        self.assertEqual(smoke.base_url, "https://dhanvantari.example")


if __name__ == "__main__":
    unittest.main()
