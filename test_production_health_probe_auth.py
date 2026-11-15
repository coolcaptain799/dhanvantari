import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from webapp.server import DhanvantariHandler


class TestProductionHealthProbeAuthentication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), DhanvantariHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get(self, path):
        request = Request(self.base + path, method="GET")
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_readiness_probe_is_public_and_minimal_in_production(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_ENV": "production",
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "x" * 40,
        }, clear=False), patch(
            "database.health.database_health",
            return_value={"status": "ready", "backend": "postgresql", "dsn": "must-not-leak"},
        ):
            status, body = self.get("/api/health/ready")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ready", "application": "Dhanvantari"})

    def test_unready_database_returns_503_without_diagnostics(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_ENV": "production",
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "x" * 40,
        }, clear=False), patch(
            "database.health.database_health",
            return_value={"status": "unavailable", "error": "private driver diagnostic"},
        ):
            status, body = self.get("/api/health/ready")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"status": "not_ready", "application": "Dhanvantari"})

    def test_readiness_probe_fails_closed_when_database_health_raises(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_ENV": "production",
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "x" * 40,
        }, clear=False), patch(
            "database.health.database_health",
            side_effect=RuntimeError("private connection diagnostic"),
        ):
            status, body = self.get("/api/health/ready")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"status": "not_ready", "application": "Dhanvantari"})
        self.assertNotIn("private connection diagnostic", json.dumps(body))

    def test_readiness_probe_fails_closed_when_database_path_resolution_raises(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_ENV": "production",
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "x" * 40,
        }, clear=False), patch(
            "database.profile_repository._database_path",
            side_effect=RuntimeError("private path diagnostic"),
        ):
            status, body = self.get("/api/health/ready")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"status": "not_ready", "application": "Dhanvantari"})

    def test_regular_api_remains_protected(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_ENV": "production",
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "x" * 40,
        }, clear=False):
            status, body = self.get("/api/sources/registry")
        self.assertEqual(status, 401)
        self.assertEqual(body["status"], "unauthorized")


if __name__ == "__main__":
    unittest.main()
