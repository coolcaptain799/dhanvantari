import unittest
from webapp.server import _build_clinical_ddi_evidence_payload


class TestClinicalDDIResponsePayload(unittest.TestCase):
    def test_pk_evidence_and_attribution_are_exposed(self):
        source = {
            "status": "retrieved_for_review",
            "partners": {"perpetrator": {"sections": [{"value": "Section 7"}]}},
            "clinical_pk_evidence": {
                "status": "found", "evidence_count": 1, "records": [{"auc_ratio": 1.5}]
            },
            "evidence_attribution": {
                "status": "classified", "pairwise_conclusion": "not_established", "partners": {}
            },
            "interpretation_status": "pairwise_interpretation_pending",
            "interpretation_policy": "No inference from co-mention.",
        }
        result = _build_clinical_ddi_evidence_payload(source)
        self.assertEqual(result["clinical_pk_evidence"]["evidence_count"], 1)
        self.assertEqual(result["clinical_pk_evidence"]["records"][0]["auc_ratio"], 1.5)
        self.assertEqual(result["evidence_attribution"]["status"], "classified")
        self.assertEqual(result["partner_evidence"]["perpetrator"]["sections"][0]["value"], "Section 7")

    def test_missing_pk_is_explicit_not_silently_omitted(self):
        result = _build_clinical_ddi_evidence_payload({"partners": {}})
        self.assertEqual(result["clinical_pk_evidence"]["status"], "not_available")
        self.assertEqual(result["clinical_pk_evidence"]["records"], [])


if __name__ == "__main__":
    unittest.main()
