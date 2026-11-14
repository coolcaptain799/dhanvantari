import unittest
from copy import deepcopy

from engine.logd_interpretation import interpret_logd_observations


def observation(
    value,
    ph=7.4,
    method="Shake flask",
    source_type="Acid",
    evidence_type="experimental",
    reference="1",
    quality_status="not_flagged",
):
    return {
        "value": value,
        "pH": ph,
        "method_type": method,
        "source_type": source_type,
        "evidence_type": evidence_type,
        "reference_raw": reference,
        "source_doi": "10.5281/zenodo.13208946",
        "quality_status": quality_status,
        "raw_record": {"logD": str(value), "pH": str(ph)},
    }


class LogDInterpretationTests(unittest.TestCase):

    def test_empty_input_returns_no_observations(self):
        result = interpret_logd_observations([])
        self.assertEqual(result["status"], "no_observations")
        self.assertEqual(result["summary"]["observation_count"], 0)
        self.assertEqual(result["groups"], [])

    def test_same_group_conflicting_values_are_reported_not_averaged(self):
        source = [
            observation(1.44, reference="1"),
            observation(1.07, reference="2"),
        ]
        result = interpret_logd_observations(source)
        group = result["groups"][0]
        self.assertEqual(group["conflict_status"], "conflicting_values")
        self.assertEqual(group["recorded_values"], [1.07, 1.44])
        self.assertEqual(group["observation_count"], 2)
        self.assertFalse(result["summary"]["averaging_performed"])
        self.assertFalse(result["summary"]["preferred_value_selected"])

    def test_different_ph_values_are_separate_groups(self):
        result = interpret_logd_observations([
            observation(1.2, ph=6.5),
            observation(1.4, ph=7.4),
        ])
        self.assertEqual(result["summary"]["comparison_group_count"], 2)
        self.assertTrue(all(
            group["conflict_status"] == "no_conflict_detected"
            for group in result["groups"]
        ))

    def test_different_methods_are_not_compared_as_one_group(self):
        result = interpret_logd_observations([
            observation(1.3, method="Potentiometric"),
            observation(1.1, method="Shake flask"),
        ])
        self.assertEqual(result["summary"]["comparison_group_count"], 2)
        self.assertEqual(result["summary"]["conflicting_group_count"], 0)

    def test_different_source_chemical_form_labels_are_separate(self):
        result = interpret_logd_observations([
            observation(1.3, source_type="Acid"),
            observation(1.1, source_type="Base"),
        ])
        self.assertEqual(result["summary"]["comparison_group_count"], 2)
        self.assertEqual(
            {group["source_type"] for group in result["groups"]},
            {"Acid", "Base"},
        )

    def test_evidence_types_are_not_mixed(self):
        result = interpret_logd_observations([
            observation(1.3, evidence_type="experimental"),
            observation(1.1, evidence_type="calculated"),
        ])
        self.assertEqual(result["summary"]["comparison_group_count"], 2)

    def test_review_required_observations_are_counted_and_retained(self):
        result = interpret_logd_observations([
            observation(
                7.4, ph=7.4, quality_status="review_required"
            )
        ])
        self.assertEqual(
            result["summary"]["review_required_observation_count"], 1
        )
        self.assertEqual(
            result["groups"][0]["observations"][0]["quality_status"],
            "review_required",
        )

    def test_raw_references_and_source_provenance_are_retained(self):
        result = interpret_logd_observations([
            observation(1.4, reference="13.26")
        ])
        item = result["groups"][0]["observations"][0]
        self.assertEqual(item["reference_raw"], "13.26")
        self.assertEqual(item["source_doi"], "10.5281/zenodo.13208946")
        self.assertEqual(item["raw_record"]["logD"], "1.4")

    def test_input_observations_are_not_mutated(self):
        source = [observation(1.4)]
        original = deepcopy(source)
        interpret_logd_observations(source)
        self.assertEqual(source, original)

    def test_duplicate_observations_are_preserved_not_silently_dropped(self):
        source = [
            observation(1.4, reference="1"),
            observation(1.4, reference="1"),
        ]
        result = interpret_logd_observations(source)
        self.assertEqual(result["summary"]["observation_count"], 2)
        self.assertEqual(result["groups"][0]["observation_count"], 2)
        self.assertEqual(result["groups"][0]["distinct_value_count"], 1)

    def test_invalid_observation_type_is_rejected(self):
        with self.assertRaises(ValueError):
            interpret_logd_observations(["not a dictionary"])

    def test_missing_or_non_numeric_value_is_rejected(self):
        with self.assertRaises(ValueError):
            interpret_logd_observations([{"pH": 7.4}])

    def test_non_finite_ph_is_rejected(self):
        with self.assertRaises(ValueError):
            interpret_logd_observations([observation(1.4, ph=float("nan"))])

    def test_none_input_is_rejected(self):
        with self.assertRaises(TypeError):
            interpret_logd_observations(None)


if __name__ == "__main__":
    unittest.main()