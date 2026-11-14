import unittest

from engine.adme_comparison import (
    normalize_comparison_value,
    compare_normalized_values,
    compare_field_evidence,
)
from engine.adme_evidence import create_evidence


class ADMEComparisonTests(unittest.TestCase):
    def compare(self, field, value_a, unit_a, value_b, unit_b):
        a = normalize_comparison_value(value_a, unit_a, field_name=field)
        b = normalize_comparison_value(value_b, unit_b, field_name=field)
        return compare_normalized_values(a, b, field_name=field)

    def test_half_life_hours_and_minutes_agree(self):
        self.assertEqual(
            self.compare("elimination.half_life", 2, "hours", 120, "minutes"),
            "agreement",
        )

    def test_tmax_minutes_and_hours_agree(self):
        self.assertEqual(
            self.compare("absorption.tmax", "90 minutes", None, "1.5 hours", None),
            "agreement",
        )

    def test_half_life_range_and_boundary_value_overlap(self):
        self.assertEqual(
            self.compare("elimination.half_life", "1.8-2.0 hours", None, "120 minutes", None),
            "overlap",
        )

    def test_distinct_bioavailability_percentages_differ(self):
        self.assertEqual(
            self.compare("absorption.bioavailability", "88%", "%", "90%", "%"),
            "difference",
        )

    def test_incompatible_units_are_not_compared_as_equal(self):
        self.assertEqual(
            self.compare("absorption.bioavailability", "88%", "%", "0.88", None),
            "unit_context_incompatible",
        )

    def test_qualitative_food_effect_can_match(self):
        self.assertEqual(
            self.compare(
                "absorption.food_effect",
                "Food does not affect absorption", None,
                "No clinically significant food effect", None,
            ),
            "qualitative_agreement",
        )

    def test_clearance_compound_unit_is_preserved(self):
        value = normalize_comparison_value(
            "0.27 L/h/kg", None, field_name="elimination.clearance"
        )
        self.assertEqual(value["unit"], "l/h/kg")

    def test_volume_distribution_unit_is_preserved(self):
        value = normalize_comparison_value(
            "0.9 L/kg", None, field_name="distribution.volume_of_distribution"
        )
        self.assertEqual(value["unit"], "l/kg")

    def test_number_words_are_normalized(self):
        value = normalize_comparison_value(
            "half-life is two hours", None, field_name="elimination.half_life"
        )
        self.assertEqual(value["minimum"], 2.0)

    def test_single_candidate_is_single_source(self):
        evidence = create_evidence(
            2, "hours", "DailyMed", 1, "regulatory_label",
            {"section": "12.3"},
        )
        result = compare_field_evidence(
            [evidence], field_name="elimination.half_life"
        )
        self.assertEqual(result["status"], "single_source")
        self.assertEqual(result["source_count"], 1)

    def test_empty_candidates_return_no_evidence(self):
        result = compare_field_evidence(
            [], field_name="elimination.half_life"
        )
        self.assertEqual(result["status"], "no_evidence")
        self.assertEqual(result["source_count"], 0)

    def test_original_evidence_values_are_not_mutated(self):
        evidence_a = create_evidence(
            2, "hours", "DailyMed", 1, "regulatory_label",
            {"section": "12.3"},
        )
        evidence_b = create_evidence(
            120, "minutes", "PubChem", 2, "curated",
            {"section": "pharmacokinetics"},
        )
        before_a = evidence_a.to_dict().copy()
        before_b = evidence_b.to_dict().copy()
        compare_field_evidence(
            [evidence_a, evidence_b],
            field_name="elimination.half_life",
        )
        self.assertEqual(evidence_a.to_dict(), before_a)
        self.assertEqual(evidence_b.to_dict(), before_b)


if __name__ == "__main__":
    unittest.main()
