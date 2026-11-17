"""HTTP API response contracts for medicine lookup outcomes."""

import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen
from unittest.mock import patch

from webapp.server import create_server


class MedicineAPIResponseContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get_json(self, query="acetaminophen"):
        url = f"http://127.0.0.1:{self.port}/api/medicine?q={query}"
        with urlopen(url, timeout=3) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def get_error_json(self, query="acetaminophen"):
        url = f"http://127.0.0.1:{self.port}/api/medicine?q={query}"
        with self.assertRaises(HTTPError) as raised:
            urlopen(url, timeout=3)
        return raised.exception.code, json.loads(raised.exception.read().decode("utf-8"))

    def test_complete_lookup_returns_stable_success_envelope(self):
        record = {
            "identity": {"generic_name": "paracetamol", "resolution_status": "resolved"},
            "evidence": {"status": "available", "sources": ["RxNorm"]},
        }
        with patch("webapp.server.aggregate_medicine_dict", return_value=record):
            status, payload = self.get_json()
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["query"], "acetaminophen")
        self.assertEqual(payload["record"]["identity"]["generic_name"], "paracetamol")
        self.assertIn("unified_profile_summary", payload["record"])

    def test_partial_evidence_is_returned_without_claiming_full_coverage(self):
        record = {
            "identity": {"generic_name": "paracetamol", "resolution_status": "resolved"},
            "evidence": {
                "status": "partial",
                "sources": ["RxNorm"],
                "missing_domains": ["pharmacodynamics", "admet"],
            },
        }
        with patch("webapp.server.aggregate_medicine_dict", return_value=record):
            status, payload = self.get_json()
        self.assertEqual(status, 200)
        self.assertEqual(payload["record"]["evidence"]["status"], "partial")
        self.assertEqual(
            payload["record"]["evidence"]["missing_domains"],
            ["pharmacodynamics", "admet"],
        )

    def test_unresolved_identity_is_preserved_not_relabelled_as_a_match(self):
        record = {
            "identity": {
                "resolution_status": "unresolved",
                "generic_name": None,
                "candidates": [],
            },
            "evidence": {"status": "not_available", "sources": []},
        }
        with patch("webapp.server.aggregate_medicine_dict", return_value=record):
            status, payload = self.get_json("unknown-compound-xyz")
        self.assertEqual(status, 200)
        self.assertEqual(payload["record"]["identity"]["resolution_status"], "unresolved")
        self.assertIsNone(payload["record"]["identity"]["generic_name"])

    def test_malformed_engine_result_fails_closed_with_sanitized_error(self):
        with patch("webapp.server.aggregate_medicine_dict", return_value=["not", "a", "profile"]):
            status, payload = self.get_error_json()
        self.assertEqual(status, 502)
        self.assertEqual(payload["code"], "MEDICINE_LOOKUP_FAILED")
        self.assertNotIn("detail", payload)

    def test_unsupported_evidence_object_fails_closed_without_leaking_details(self):
        class UnsupportedEvidence:
            pass

        record = {
            "identity": {"generic_name": "paracetamol", "resolution_status": "resolved"},
            "pharmacology": {
                "pharmacodynamics": {
                    "mechanism": [{
                        "value": "example",
                        "source": "DailyMed",
                        "evidence_type": "regulatory_label",
                        "evidence": {"raw": UnsupportedEvidence()},
                    }]
                }
            },
        }
        with patch("webapp.server.aggregate_medicine_dict", return_value=record):
            status, payload = self.get_error_json()

        self.assertEqual(status, 502)
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["code"], "MEDICINE_LOOKUP_FAILED")
        serialized = json.dumps(payload)
        self.assertNotIn("UnsupportedEvidence", serialized)
        self.assertNotIn("raw", serialized)

    def test_provider_timeout_fails_closed_without_leaking_exception_text(self):
        failure = TimeoutError("private-provider.example token=do-not-disclose")
        with patch("webapp.server.aggregate_medicine_dict", side_effect=failure):
            status, payload = self.get_error_json()
        self.assertEqual(status, 502)
        self.assertEqual(payload["code"], "MEDICINE_LOOKUP_FAILED")
        serialized = json.dumps(payload)
        self.assertNotIn("private-provider.example", serialized)
        self.assertNotIn("do-not-disclose", serialized)


if __name__ == "__main__":
    unittest.main()
