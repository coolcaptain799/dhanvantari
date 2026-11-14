import unittest

from engine.adme_comparison import (
    normalize_comparison_value,
    compare_normalized_values,
)


class ADMEComparisonRegressionTests(unittest.TestCase):
    def compare(self, field, value_a, value_b):
        a = normalize_comparison_value(value_a, field_name=field)
        b = normalize_comparison_value(value_b, field_name=field)
        return compare_normalized_values(a, b, field_name=field)

    def test_food_no_effect_statements_agree(self):
        self.assertEqual(
            self.compare(
                "absorption.food_effect",
                "Food does not affect absorption",
                "No clinically significant food effect",
            ),
            "qualitative_agreement",
        )

    def test_food_no_effect_and_increase_are_different(self):
        self.assertEqual(
            self.compare(
                "absorption.food_effect",
                "Food has no clinically meaningful effect on absorption.",
                "Food increases Cmax by 30%.",
            ),
            "qualitative_difference",
        )

    def test_food_increase_and_decrease_are_different(self):
        self.assertEqual(
            self.compare(
                "absorption.food_effect",
                "Food increases Cmax by 30%.",
                "Food decreases Cmax by 20%.",
            ),
            "qualitative_difference",
        )

    def test_renal_unchanged_fraction_not_compared_with_total_recovery(self):
        self.assertEqual(
            self.compare(
                "elimination.renal_excretion",
                "Less than 1% of the dose is excreted unchanged in urine.",
                "50% of the dose is recovered in urine.",
            ),
            "insufficient_information",
        )

    def test_renal_same_measure_different_percentages_differ(self):
        self.assertEqual(
            self.compare(
                "elimination.renal_excretion",
                "Less than 1% of the dose is excreted unchanged in urine.",
                "50% of the dose is excreted unchanged in urine.",
            ),
            "difference",
        )

    def test_renal_same_measure_same_percentage_agrees(self):
        statement = "Less than 1% of the dose is excreted unchanged in urine."
        self.assertEqual(
            self.compare(
                "elimination.renal_excretion",
                statement,
                statement,
            ),
            "agreement",
        )


if __name__ == "__main__":
    unittest.main()
