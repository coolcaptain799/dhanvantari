import unittest

from engine.pharmacokinetics import _extract_absorption
from engine.pubchem_mapper import _extract_tmax


class TmaxExtractionRegressionTests(unittest.TestCase):
    def test_explicit_tmax(self):
        self.assertEqual(_extract_tmax("Tmax is 2 hours."), "2 hours")

    def test_time_to_peak_phrase(self):
        self.assertEqual(
            _extract_tmax("The time to peak plasma concentration was 90 minutes."),
            "90 minutes",
        )

    def test_peak_concentration_at_time(self):
        self.assertEqual(
            _extract_tmax("Peak plasma concentration was 5 ng/mL at 2 hours."),
            "2 hours",
        )

    def test_cmax_reached_at_time(self):
        self.assertEqual(
            _extract_tmax("Cmax was reached at 2 hours after dosing."),
            "2 hours",
        )

    def test_highest_concentration_after_dose(self):
        self.assertEqual(
            _extract_tmax(
                "Acetaminophen reaches its highest plasma concentration "
                "90 minutes after ingestion."
            ),
            "90 minutes",
        )

    def test_half_life_is_not_tmax(self):
        sentence = (
            "Peak plasma concentration was 5 ng/mL; "
            "elimination half-life was 6 hours."
        )
        self.assertIsNone(_extract_tmax(sentence))
        self.assertIsNone(
            _extract_absorption([sentence])["time_to_peak_concentration"]
        )

    def test_concentration_without_peak_time_is_not_tmax(self):
        sentence = "Peak plasma concentration was 5 ng/mL."
        self.assertIsNone(_extract_tmax(sentence))
        self.assertIsNone(
            _extract_absorption([sentence])["time_to_peak_concentration"]
        )

    def test_dailyMed_preserves_formulation_context(self):
        sentence = (
            "For the extended-release formulation, peak plasma concentration "
            "was 12 ng/mL at 4 hours."
        )
        self.assertEqual(
            _extract_absorption([sentence])["time_to_peak_concentration"],
            sentence,
        )


if __name__ == "__main__":
    unittest.main()
