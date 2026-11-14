import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from webapp.server import DhanvantariHandler


def _identity(status="resolved", molecular_status="matched", eligible=True):
    return {
        "status": status,
        "ddi_identity_eligible": eligible,
        "molecular_identity": {"status": molecular_status},
        "input_name": "test-drug",
    }


class TestDDIIdentityCheckEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), DhanvantariHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = "http://127.0.0.1:%s" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.recommendation_patch = patch(
            "engine.clinical_ddi_recommendation_pipeline.retrieve_pair_openfda_recommendations",
            return_value={
                "status": "recommendations_found",
                "source": "openFDA",
                "avoid_concomitant_use": [{"evidence_type": "regulatory_recommendation"}],
                "dose_adjustment": [],
                "monitoring": [],
                "evidence_count": 1,
            },
        )
        self.recommendation_mock = self.recommendation_patch.start()
        self.addCleanup(self.recommendation_patch.stop)

    def post(self, payload, path="/api/ddi/identity-check"):
        request = Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    @patch("engine.clinical_ddi_pair_retrieval.retrieve_pair_dailymed_evidence", return_value={
        "status": "retrieved_for_review", "partners": {}, 
        "interpretation_status": "pairwise_interpretation_pending",
        "interpretation_policy": "No pairwise interaction inferred."
    })
    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_matched_pair_returns_structurally_verified_identity_assessment(self, resolver, retrieval):
        resolver.side_effect = [_identity(), _identity()]
        status, body = self.post({
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["assessment_type"], "molecular_identity_pair_check")
        self.assertEqual(body["identity_status"], "structurally_matched")
        self.assertTrue(body["structural_identity_verified"])
        self.assertEqual(body["clinical_ddi_evidence"]["status"], "retrieved_for_review")
        self.assertEqual(body["clinical_ddi_evidence"]["interpretation_status"], "pairwise_interpretation_pending")
        self.assertEqual(body["clinical_recommendations"]["status"], "recommendations_found")
        self.assertEqual(body["clinical_recommendations"]["evidence_count"], 1)
        self.assertIn("evidence_support", body)
        self.assertEqual(body["evidence_support"]["status"], "assessed")
        self.assertIn("clinical_evidence_reconciliation", body)
        self.assertEqual(body["clinical_evidence_reconciliation"]["status"], "no_pair_specific_evidence")
        self.assertEqual(resolver.call_count, 2)
        retrieval.assert_called_once()
        self.recommendation_mock.assert_called_once()

    @patch("engine.clinical_ddi_pair_retrieval.retrieve_pair_dailymed_evidence", return_value={
        "status": "retrieved_for_review", "partners": {},
        "interpretation_status": "pairwise_interpretation_pending",
        "interpretation_policy": "No pairwise interaction inferred."
    })
    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_inconclusive_pair_is_not_claimed_structurally_verified(self, resolver, retrieval):
        resolver.side_effect = [
            _identity(molecular_status="inconclusive"),
            _identity(),
        ]
        status, body = self.post({
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["identity_status"], "identity_inconclusive")
        self.assertFalse(body["structural_identity_verified"])

    @patch("engine.clinical_ddi_pair_retrieval.retrieve_pair_dailymed_evidence", return_value={
        "status": "partially_blocked_by_identity", "partners": {},
        "interpretation_status": "pairwise_interpretation_pending",
        "interpretation_policy": "No pairwise interaction inferred."
    })
    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_mismatched_pair_returns_identity_conflict(self, resolver, retrieval):
        resolver.side_effect = [
            _identity(status="identity_conflict", molecular_status="mismatch", eligible=False),
            _identity(),
        ]
        status, body = self.post({
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["identity_status"], "identity_conflict")
        self.assertFalse(body["structural_identity_verified"])

    def test_missing_perpetrator_is_rejected(self):
        status, body = self.post({"affected_drug": "drug-b"})
        self.assertEqual(status, 400)
        self.assertIn("perpetrator_drug", body["message"])

    def test_missing_affected_partner_is_rejected(self):
        status, body = self.post({"perpetrator_drug": "drug-a"})
        self.assertEqual(status, 400)
        self.assertIn("affected_drug", body["message"])

    @patch("engine.clinical_ddi_correlator.resolve_and_correlate_clinical_ddi_evidence")
    def test_ddi_endpoint_does_not_leak_internal_exception_details(self, resolver):
        resolver.side_effect = RuntimeError("PRIVATE_PROVIDER_TOKEN secret.invalid/path")
        status, body = self.post({
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
        })
        self.assertEqual(status, 502)
        serialized = json.dumps(body)
        self.assertNotIn("PRIVATE_PROVIDER_TOKEN", serialized)
        self.assertNotIn("secret.invalid", serialized)
        self.assertEqual(body["code"], "DDI_IDENTITY_ASSESSMENT_FAILED")

    def test_unknown_post_route_is_not_found(self):
        status, body = self.post({
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
        }, path="/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(body["status"], "not_found")


if __name__ == "__main__":
    unittest.main()
