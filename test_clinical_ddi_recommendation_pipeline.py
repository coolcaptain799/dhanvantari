import unittest
from unittest.mock import patch

from engine.clinical_ddi_recommendation_pipeline import (
    retrieve_pair_openfda_recommendations,
)


def _identity(name):
    return {
        "status": "resolved",
        "ddi_identity_eligible": True,
        "rxnorm": {"status": "success", "normalized_name": name},
        "molecular_identity": {"status": "matched"},
    }


def _pair_identity(perpetrator="fluconazole", affected="drug-b"):
    return {
        "perpetrator": _identity(perpetrator),
        "affected": _identity(affected),
    }


def _label(generic="fluconazole", statement=None, set_id="SET-1", version="3"):
    if statement is None:
        statement = (
            "Avoid concomitant use of fluconazole with drug-b. "
            "Dosage adjustment of drug-b may be necessary. "
            "Cardiac Monitoring: Careful monitoring of QT interval in "
            "patients receiving fluconazole and drug-b is recommended."
        )
    return {
        "set_id": set_id,
        "id": "LABEL-" + set_id,
        "version": version,
        "effective_time": "20261015",
        "openfda": {
            "generic_name": [generic],
            "application_number": ["NDA123456"],
            "spl_set_id": [set_id],
        },
        "drug_interactions": [statement],
    }


class ClinicalDDIRecommendationPipelineTests(unittest.TestCase):
    def test_connected_pipeline_extracts_all_three_recommendation_domains(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(),
            "fluconazole",
            "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label()}]},
        )
        self.assertEqual(result["status"], "recommendations_found")
        self.assertEqual(result["counts"], {
            "avoid_concomitant_use": 1,
            "dose_adjustment": 1,
            "monitoring": 1,
        })
        avoid = result["avoid_concomitant_use"][0]
        dose = result["dose_adjustment"][0]
        monitoring = result["monitoring"][0]
        self.assertEqual(avoid["evidence"]["recommendation_type"], "avoid_concomitant_use")
        self.assertEqual(dose["evidence"]["recommendation_type"], "dose_adjustment")
        self.assertEqual(monitoring["evidence"]["recommendation_type"], "monitoring")
        self.assertEqual(avoid["evidence"]["source_provenance"]["set_id"], "SET-1")
        self.assertEqual(dose["evidence"]["source_provenance"]["effective_time"], "20261015")
        self.assertEqual(monitoring["evidence"]["source_provenance"]["application_number"], "NDA123456")

    def test_identity_gate_prevents_source_retrieval(self):
        identity = _pair_identity()
        identity["affected"]["ddi_identity_eligible"] = False
        with patch(
            "engine.clinical_ddi_recommendation_pipeline.get_fda_label_by_generic_name"
        ) as retrieve:
            result = retrieve_pair_openfda_recommendations(
                identity, "fluconazole", "drug-b"
            )
        retrieve.assert_not_called()
        self.assertEqual(result["status"], "blocked_by_identity_gate")
        self.assertEqual(result["evidence_count"], 0)

    def test_identity_conflict_prevents_source_retrieval(self):
        identity = _pair_identity()
        identity["perpetrator"]["ddi_identity_eligible"] = False
        identity["perpetrator"]["status"] = "identity_conflict"
        result = retrieve_pair_openfda_recommendations(
            identity, "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label()}]},
        )
        self.assertEqual(result["status"], "blocked_by_identity_gate")
        self.assertEqual(result["evidence_count"], 0)

    def test_combination_product_label_is_rejected(self):
        raw = _label()
        raw["openfda"]["generic_name"] = ["fluconazole", "another ingredient"]
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": raw}]},
        )
        self.assertEqual(result["status"], "no_validated_label")
        self.assertEqual(result["rejected_label_count"], 1)

    def test_wrong_generic_label_is_rejected(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label("ketoconazole")}]},
        )
        self.assertEqual(result["status"], "no_validated_label")
        self.assertEqual(result["rejected_label_count"], 1)

    def test_source_failure_is_not_misreported_as_no_interaction(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "error", "message": "service unavailable"},
        )
        self.assertEqual(result["status"], "source_error")
        self.assertNotIn("service unavailable", result["source_message"])
        self.assertIn("provider diagnostics were withheld", result["source_message"])
        self.assertIn("No negative interaction conclusion", result["interpretation_limit"])

    def test_provider_exception_details_are_not_returned_to_callers(self):
        with patch(
            "engine.clinical_ddi_recommendation_pipeline.get_fda_label_by_generic_name",
            side_effect=RuntimeError("PRIVATE_API_TOKEN=https://provider.invalid/request"),
        ):
            result = retrieve_pair_openfda_recommendations(
                _pair_identity(), "fluconazole", "drug-b"
            )
        self.assertEqual(result["status"], "source_error")
        self.assertNotIn("PRIVATE_API_TOKEN", str(result))
        self.assertNotIn("provider.invalid", str(result))

    def test_success_response_without_labels_is_retrieval_incomplete(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success"},
        )
        self.assertEqual(result["status"], "retrieval_incomplete")
        self.assertEqual(result["evidence_count"], 0)
        self.assertIn("no negative interaction conclusion", result["interpretation_limit"])

    def test_valid_label_without_recommendations_is_explicitly_limited(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{
                "raw_record": _label(statement="No specific recommendation text is present.")
            }]},
        )
        self.assertEqual(result["status"], "no_recommendations_identified")
        self.assertEqual(result["evidence_count"], 0)
        self.assertIn("not proof of safety", result["interpretation_limit"])

    def test_other_drug_pair_recommendation_is_not_attributed(self):
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{
                "raw_record": _label(statement="Avoid concomitant use of drug-x with drug-y.")
            }]},
        )
        self.assertEqual(result["status"], "no_recommendations_identified")
        self.assertEqual(result["counts"]["avoid_concomitant_use"], 0)

    def test_duplicate_recommendations_are_retained_and_annotated(self):
        statement = "Avoid concomitant use of fluconazole with drug-b."
        result = retrieve_pair_openfda_recommendations(
            _pair_identity(), "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [
                {"raw_record": _label(statement=statement, set_id="SET-A")},
                {"raw_record": _label(statement=statement, set_id="SET-B")},
            ]},
        )
        records = result["avoid_concomitant_use"]
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["evidence"]["duplicate_group_id"],
                         records[1]["evidence"]["duplicate_group_id"])
        self.assertEqual(records[0]["evidence"]["duplicate_record_count"], 2)

    def test_source_label_identity_must_match_resolved_identity(self):
        identity = _pair_identity("fluconazole", "drug-b")
        identity["perpetrator"]["rxnorm"]["normalized_name"] = "fluconazole"
        result = retrieve_pair_openfda_recommendations(
            identity, "brand-alias", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label("brand-alias")}]},
        )
        self.assertEqual(result["status"], "no_validated_label")

    def test_network_retrieval_uses_resolved_generic_identity(self):
        expected = {"status": "success", "labels": [{"raw_record": _label()}]}
        with patch(
            "engine.clinical_ddi_recommendation_pipeline.get_fda_label_by_generic_name",
            return_value=expected,
        ) as retrieve:
            result = retrieve_pair_openfda_recommendations(
                _pair_identity(), "fluconazole", "drug-b"
            )
        retrieve.assert_called_once_with("fluconazole", limit=20)
        self.assertEqual(result["status"], "recommendations_found")

    def test_inconclusive_structure_is_disclosed_not_silently_promoted(self):
        identity = _pair_identity()
        identity["affected"]["molecular_identity"] = {"status": "inconclusive"}
        result = retrieve_pair_openfda_recommendations(
            identity, "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label()}]},
        )
        self.assertEqual(result["status"], "recommendations_found")
        self.assertEqual(result["identity_status"], "identity_inconclusive")
        self.assertIn("monitoring", result["extractor_coverage"])
        self.assertIn("fluconazole", result["extractor_coverage"]["monitoring"])

    def test_invalid_identity_payload_fails_closed(self):
        result = retrieve_pair_openfda_recommendations(
            None, "fluconazole", "drug-b",
            label_result={"status": "success", "labels": [{"raw_record": _label()}]},
        )
        self.assertEqual(result["status"], "identity_unavailable")
        self.assertEqual(result["evidence_count"], 0)


if __name__ == "__main__":
    unittest.main()
