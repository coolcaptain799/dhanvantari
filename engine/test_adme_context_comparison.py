import unittest

from engine.adme_comparison import compare_field_evidence
from engine.adme_evidence import create_evidence


def item(value, source, evidence, unit="hours"):
    return create_evidence(
        value=value,
        unit=unit,
        source=source,
        source_priority=1,
        evidence_type="literature",
        evidence=evidence,
    )


class ADMEContextComparisonTests(unittest.TestCase):
    def test_human_and_rat_half_life_are_incomparable(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Half-life in healthy human volunteers"),
                item("8 hours", "SourceB", "Half-life in rats"),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["status"], "incomparable")
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertIn("species", pair["context_mismatches"])

    def test_adult_and_paediatric_half_life_are_incomparable(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {"population": "adult"}),
                item("3 hours", "SourceB", {"population": "paediatric"}),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["status"], "incomparable")
        self.assertIn(
            "population",
            result["pairwise_comparisons"][0]["context_mismatches"],
        )

    def test_unknown_context_is_not_assumed_incompatible(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {"section": "PK"}),
                item("120 minutes", "SourceB", "Half-life reported", unit="minutes"),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["pairwise_comparisons"][0]["comparison"], "agreement")

    def test_same_human_context_allows_numeric_comparison(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Half-life in healthy adults"),
                item("120 minutes", "SourceB", "Half-life in human volunteers", unit="minutes"),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["pairwise_comparisons"][0]["comparison"], "agreement")

    def test_explicit_species_does_not_suppress_population_inference(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {
                    "species": "human",
                    "source_observations": [{"matched_text": "Half-life in paediatric patients"}],
                }),
                item("3 hours", "SourceB", {
                    "species": "human",
                    "population": "adult",
                }),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertEqual(pair["context_a"]["species"], "human")
        self.assertEqual(pair["context_a"]["population"], "paediatric")
        self.assertEqual(pair["context_b"]["population"], "adult")

    def test_explicit_population_does_not_suppress_species_inference(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {
                    "population": "adult",
                    "source_observations": [{"matched_text": "Half-life in rats"}],
                }),
                item("3 hours", "SourceB", {
                    "population": "adult",
                    "species": "human",
                }),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertEqual(pair["context_a"]["species"], "animal")
        self.assertEqual(pair["context_b"]["species"], "human")

    def test_mixed_species_text_remains_unknown_instead_of_preferring_animals(self):
        result = compare_field_evidence(
            [
                item(
                    "2 hours",
                    "SourceA",
                    "Half-life reported in rats and healthy human volunteers",
                ),
                item("8 hours", "SourceB", "Half-life in rats"),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertNotIn("species", pair["context_a"])
        self.assertEqual(pair["context_b"]["species"], "animal")
        self.assertNotEqual(pair["comparison"], "context_incompatible")

    def test_mixed_age_group_text_remains_unknown_instead_of_preferring_children(self):
        result = compare_field_evidence(
            [
                item(
                    "2 hours",
                    "SourceA",
                    "Half-life reported in children and adult patients",
                ),
                item("8 hours", "SourceB", {"population": "adult"}),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertNotIn("population", pair["context_a"])
        self.assertEqual(pair["context_b"]["population"], "adult")
        self.assertNotEqual(pair["comparison"], "context_incompatible")

    def test_species_context_guard_applies_to_absorption_pk_fields(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Human study"),
                item("8 hours", "SourceB", "Rat study"),
            ],
            field_name="absorption.tmax",
        )
        self.assertEqual(
            result["pairwise_comparisons"][0]["comparison"],
            "context_incompatible",
        )

    def test_species_context_guard_applies_to_clearance(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Human study"),
                item("8 hours", "SourceB", "Rat study"),
            ],
            field_name="elimination.clearance",
        )
        self.assertEqual(
            result["pairwise_comparisons"][0]["comparison"],
            "context_incompatible",
        )

    def test_route_mismatch_blocks_absorption_comparison(self):
        result = compare_field_evidence(
            [
                item("1 hour", "SourceA", {"route": "oral"}),
                item("0.2 hour", "SourceB", {"route": "intravenous"}),
            ],
            field_name="absorption.tmax",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertIn("route", pair["context_mismatches"])

    def test_formulation_mismatch_blocks_absorption_comparison(self):
        result = compare_field_evidence(
            [
                item("1 hour", "SourceA", {"formulation": "immediate release"}),
                item("4 hours", "SourceB", {"formulation": "extended release"}),
            ],
            field_name="absorption.tmax",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertIn("formulation", pair["context_mismatches"])

    def test_route_mismatch_does_not_block_half_life_comparison(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {"route": "oral"}),
                item("3 hours", "SourceB", {"route": "intravenous"}),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(
            result["pairwise_comparisons"][0]["comparison"],
            "difference",
        )

    def test_context_details_are_returned_for_traceability(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Human half-life"),
                item("8 hours", "SourceB", "Rat half-life"),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["context_a"]["species"], "human")
        self.assertEqual(pair["context_b"]["species"], "animal")
        self.assertEqual(pair["context_mismatches"], ["species"])

    def test_missing_context_remains_unknown(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {"section": "12.3"}),
                item("8 hours", "SourceB", {"section": "pharmacokinetics"}),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["pairwise_comparisons"][0]["comparison"], "difference")

    def test_therapeutic_and_overdose_half_life_are_incomparable(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Half-life after a therapeutic dose"),
                item("8 hours", "SourceB", "Half-life after an overdose"),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertIn("dose_condition", pair["context_mismatches"])
        self.assertEqual(pair["context_a"]["dose_condition"], "therapeutic")
        self.assertEqual(pair["context_b"]["dose_condition"], "overdose")

    def test_same_dose_condition_allows_numeric_comparison(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Half-life after a therapeutic dose"),
                item("120 minutes", "SourceB", "Half-life after therapeutic doses", unit="minutes"),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["pairwise_comparisons"][0]["comparison"], "agreement")

    def test_overdose_context_is_comparable_with_overdose_context(self):
        result = compare_field_evidence(
            [
                item("8 hours", "SourceA", "Half-life after overdose"),
                item("9 hours", "SourceB", "Half-life following an overdose"),
            ],
            field_name="elimination.half_life",
        )
        self.assertEqual(result["pairwise_comparisons"][0]["comparison"], "difference")

    def test_nested_source_observations_supply_dose_context(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", {
                    "source_observations": [
                        {"matched_text": "Half-life after a therapeutic dose"}
                    ]
                }),
                item("8 hours", "SourceB", {
                    "source_observations": [
                        {"matched_text": "Half-life after an overdose"}
                    ]
                }),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "context_incompatible")
        self.assertIn("dose_condition", pair["context_mismatches"])

    def test_combined_therapeutic_and_overdose_text_is_marked_multiple(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Therapeutic dose half-life; after overdose it increases"),
                item("3 hours", "SourceB", "Therapeutic dose half-life; after overdose it increases"),
            ],
            field_name="elimination.half_life",
        )
        pair = result["pairwise_comparisons"][0]
        self.assertEqual(pair["comparison"], "difference")
        self.assertEqual(pair["context_a"]["dose_condition"], "multiple")
        self.assertEqual(pair["context_b"]["dose_condition"], "multiple")

    def test_species_guard_applies_to_elimination_clearance(self):
        result = compare_field_evidence(
            [
                item("2 hours", "SourceA", "Human study"),
                item("8 hours", "SourceB", "Rat study"),
            ],
            field_name="elimination.clearance",
        )
        self.assertEqual(
            result["pairwise_comparisons"][0]["comparison"],
            "context_incompatible",
        )


if __name__ == "__main__":
    unittest.main()
