import unittest

from engine.evidence_engine import assess_conflict_eligibility


def evidence(value, unit="hours", **metadata):
    return {
        "value": value,
        "unit": unit,
        "source": "Test source",
        "evidence_type": "curated",
        "evidence": metadata,
    }


class TestConflictEligibility(unittest.TestCase):
    def test_same_fact_and_units_are_eligible_with_context_gaps(self):
        a = evidence(3.0, normalized_fact="elimination_half_life")
        b = evidence(3.2, normalized_fact="elimination_half_life")
        result = assess_conflict_eligibility(a, b)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["status"], "eligible_with_context_gaps")
        self.assertIn("population", result["missing_context"])

    def test_different_fact_identity_is_ineligible(self):
        a = evidence(3, normalized_fact="half_life")
        b = evidence(88, unit="percent", normalized_fact="bioavailability")
        result = assess_conflict_eligibility(a, b)
        self.assertFalse(result["eligible"])
        self.assertIn("different_fact_identity", result["reasons"])

    def test_missing_fact_identity_is_not_guessed(self):
        a = evidence("JAK1 inhibition")
        b = evidence("JAK1 inhibition")
        result = assess_conflict_eligibility(a, b)
        self.assertFalse(result["eligible"])
        self.assertIn("missing_explicit_fact_identity", result["reasons"])

    def test_unit_mismatch_is_ineligible(self):
        a = evidence(3, "hours", normalized_fact="half_life")
        b = evidence(180, "minutes", normalized_fact="half_life")
        result = assess_conflict_eligibility(a, b)
        self.assertFalse(result["eligible"])
        self.assertIn("incompatible_or_unspecified_units", result["reasons"])

    def test_population_mismatch_is_ineligible(self):
        a = evidence(3, normalized_fact="half_life", population="adults")
        b = evidence(8, normalized_fact="half_life", population="renal impairment")
        result = assess_conflict_eligibility(a, b)
        self.assertFalse(result["eligible"])
        self.assertIn("context_mismatch:population", result["reasons"])

    def test_matching_context_is_eligible_but_not_a_conflict_finding(self):
        a = evidence(3, normalized_fact="half_life", population="adults", route="oral")
        b = evidence(3.2, normalized_fact="half_life", population="adults", route="oral")
        result = assess_conflict_eligibility(a, b)
        self.assertTrue(result["eligible"])
        self.assertIn("not a conflict or agreement finding", result["interpretation"])


if __name__ == "__main__":
    unittest.main()
