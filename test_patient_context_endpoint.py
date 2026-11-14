import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from webapp.server import DhanvantariHandler


class TestPatientContextEndpoint(unittest.TestCase):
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

    def post_raw(self, raw, path="/api/patient-context/assess"):
        request = Request(
            self.base_url + path,
            data=raw,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def post(self, payload, path="/api/patient-context/assess"):
        return self.post_raw(json.dumps(payload).encode("utf-8"), path)

    def profile(self):
        return {
            "identity": {"generic_name": "example-drug"},
            "safety": {
                "clinical_safety_intelligence": {
                    "status": "available",
                    "records": [{
                        "domain": "renal",
                        "source": "DailyMed",
                        "section": "Renal Impairment",
                        "text": "Use caution in patients with renal impairment.",
                        "provenance": {"label_set_id": "test-set", "label_version": "3"},
                        "scope": {"route": "ORAL"},
                    }],
                }
            },
        }

    def test_valid_context_returns_evidence_candidates(self):
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"renal_function": {"impairment_status": "moderate"}},
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["assessment_type"], "patient_context_evidence_matching")
        self.assertEqual(body["persistence"], "not_persisted")
        self.assertEqual(
            body["patient_context_intelligence"]["status"],
            "context_evidence_candidates_found",
        )
        self.assertEqual(
            body["patient_context_intelligence"]["matched_evidence_count"], 1
        )

    def test_pediatric_context_returns_pediatric_label_evidence(self):
        profile = self.profile()
        profile["safety"]["clinical_safety_intelligence"]["records"].append({
            "domain": "pediatric", "source": "openFDA", "text": "Pediatric use statement.",
            "provenance": {}, "scope": {},
        })
        status, body = self.post({
            "medicine_profile": profile, "patient_context": {"age_years": 8},
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["patient_context_intelligence"]["matched_evidence_count"], 1)

    def test_empty_context_is_accepted_as_not_assessed(self):
        status, body = self.post({
            "medicine_profile": self.profile(), "patient_context": {},
        })
        self.assertEqual(status, 200)
        self.assertEqual(
            body["patient_context_intelligence"]["status"],
            "no_context_factors_supplied",
        )

    def test_invalid_age_returns_bad_request(self):
        status, body = self.post({
            "medicine_profile": self.profile(), "patient_context": {"age_years": 150},
        })
        self.assertEqual(status, 400)
        self.assertIn("age_years", body["message"])

    def test_patient_identifier_is_rejected(self):
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"patient_id": "sensitive-id"},
        })
        self.assertEqual(status, 400)
        self.assertIn("identifiers", body["message"])

    def test_top_level_patient_identifier_is_rejected(self):
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"age_years": 40},
            "patient_id": "sensitive-id",
        })
        self.assertEqual(status, 400)
        self.assertIn("medicine_profile and patient_context", body["message"])

    def test_missing_medicine_profile_is_rejected(self):
        status, body = self.post({"patient_context": {"age_years": 40}})
        self.assertEqual(status, 400)
        self.assertIn("medicine_profile and patient_context", body["message"])

    def test_non_object_medicine_profile_is_rejected(self):
        status, body = self.post({
            "medicine_profile": [], "patient_context": {"age_years": 40},
        })
        self.assertEqual(status, 400)
        self.assertIn("medicine_profile", body["message"])

    def test_non_object_patient_context_is_rejected(self):
        status, body = self.post({
            "medicine_profile": self.profile(), "patient_context": ["age", 40],
        })
        self.assertEqual(status, 400)
        self.assertIn("patient_context", body["message"])

    def test_non_json_body_is_rejected(self):
        status, body = self.post_raw(b"not-json")
        self.assertEqual(status, 400)
        self.assertIn("valid UTF-8 JSON", body["message"])

    def test_json_array_body_is_rejected(self):
        status, body = self.post_raw(b"[]")
        self.assertEqual(status, 400)
        self.assertIn("object", body["message"])

    def test_oversized_body_is_rejected(self):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=3
        )
        connection.putrequest("POST", "/api/patient-context/assess")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", "524289")
        connection.endheaders()
        response = connection.getresponse()
        body = json.loads(response.read().decode("utf-8"))
        connection.close()
        self.assertEqual(response.status, 400)
        self.assertIn("524288", body["message"])


    def test_optional_verified_ddi_assessment_is_supported(self):
        ddi = {
            "identity_resolution": {
                "perpetrator": {
                    "ddi_identity_eligible": True,
                    "molecular_identity": {"status": "matched"},
                },
                "affected": {
                    "ddi_identity_eligible": True,
                    "molecular_identity": {"status": "matched"},
                },
            },
            "structural_identity_verified": True,
            "clinical_evidence_reconciliation": {
                "identity_status": "matched",
                "records": [{
                    "source": "openFDA",
                    "statement": "Use caution in elderly patients.",
                    "scope": {"population": "elderly patients"},
                    "original_record": {},
                }],
            },
        }
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"age_years": 70},
            "ddi_assessment": ddi,
        })
        self.assertEqual(status, 200)
        self.assertEqual(
            body["patient_context_intelligence"]["ddi_context_assessment"]["matched_evidence_count"],
            1,
        )

    def test_non_object_ddi_assessment_is_rejected(self):
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"age_years": 70},
            "ddi_assessment": [],
        })
        self.assertEqual(status, 400)
        self.assertIn("ddi_assessment", body["message"])

    def test_unknown_post_route_remains_not_found(self):
        status, body = self.post({
            "medicine_profile": self.profile(), "patient_context": {},
        }, path="/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(body["status"], "not_found")

    def test_endpoint_does_not_modify_supplied_profile(self):
        profile = self.profile()
        original = json.loads(json.dumps(profile))
        status, body = self.post({
            "medicine_profile": profile,
            "patient_context": {"renal_function": {"impairment_status": "mild"}},
        })
        self.assertEqual(status, 200)
        self.assertEqual(profile, original)

    def test_endpoint_returns_contextual_dosing_evidence(self):
        profile = self.profile()
        profile["safety"]["clinical_dosing_intelligence"] = {"records": [{
            "evidence_id": "renal-dose-1", "domain": "renal_dosing",
            "source": "DailyMed", "section": "Renal impairment",
            "text": "Dose adjustment may be required in renal impairment.",
            "provenance": {"label_set_id": "label-set"}, "scope": {"route": "ORAL"},
        }]}
        status, body = self.post({
            "medicine_profile": profile,
            "patient_context": {"renal_function": {"impairment_status": "moderate"}},
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["clinical_dosing_context"]["matched_evidence_count"], 1)
        self.assertEqual(body["clinical_dosing_context"]["regimen_status"], "not_calculated")
        self.assertIsNone(body["clinical_dosing_context"]["regimen"])

    def test_endpoint_does_not_echo_patient_identifiers(self):
        status, body = self.post({
            "medicine_profile": self.profile(),
            "patient_context": {"age_years": 44, "comorbidities": ["diabetes"]},
        })
        self.assertEqual(status, 200)
        encoded = json.dumps(body)
        self.assertNotIn("sensitive-id", encoded)
        self.assertNotIn("date_of_birth", encoded)


if __name__ == "__main__":
    unittest.main()
