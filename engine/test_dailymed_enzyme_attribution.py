import unittest

from engine.dailymed_mapper import map_dailymed_to_evidence


class TestDailyMedEnzymeEvidenceAttribution(unittest.TestCase):

    def _enzyme_evidence(self, enzyme, text):
        adme = {"metabolism": {"metabolizing_enzymes": [enzyme]}}
        sections = [{"title": "Pharmacokinetics", "text": text}]
        evidence = map_dailymed_to_evidence(adme, sections)
        return evidence.get("metabolism.metabolizing_enzymes", [])

    def test_cyp_inhibitor_only_sentence_is_not_metabolism_evidence(self):
        records = self._enzyme_evidence(
            "CYP2C19",
            "CYP2C19 inhibitors may increase exposure to concomitant substrates."
        )
        self.assertEqual(records, [])

    def test_cyp_inducer_only_sentence_is_not_metabolism_evidence(self):
        records = self._enzyme_evidence(
            "CYP3A4",
            "CYP3A4 inducers may decrease the plasma concentration of the drug."
        )
        self.assertEqual(records, [])

    def test_omeprazole_specific_metabolism_sentence_is_attributed(self):
        sentence = "CYP2C19 is involved in omeprazole metabolism."
        records = self._enzyme_evidence("CYP2C19", sentence)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, sentence)

    def test_omeprazole_generic_cyp_sentence_is_attributed(self):
        sentence = (
            "Omeprazole is extensively metabolized by the "
            "cytochrome P450 enzyme system."
        )
        records = self._enzyme_evidence("cytochrome P450", sentence)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, sentence)

    def test_abrocitinib_metabolism_sentence_supports_each_explicit_isozyme(self):
        sentence = (
            "The metabolism of abrocitinib is mediated by multiple CYP enzymes, "
            "CYP2C19 (~53%), CYP2C9 (~30%), CYP3A4 (~11%) and CYP2B6 (~6%)."
        )
        adme = {
            "metabolism": {
                "metabolizing_enzymes": [
                    "CYP2C19", "CYP2C9", "CYP3A4", "CYP2B6"
                ]
            }
        }
        sections = [{"title": "Pharmacokinetics", "text": sentence}]
        evidence = map_dailymed_to_evidence(adme, sections)
        records = evidence["metabolism.metabolizing_enzymes"]
        self.assertEqual(len(records), 4)
        self.assertEqual(
            {record.value for record in records},
            {"CYP2C19", "CYP2C9", "CYP3A4", "CYP2B6"},
        )
        self.assertTrue(all(record.evidence == sentence for record in records))

    def test_ddi_sentence_does_not_leak_when_metabolism_sentence_exists(self):
        metabolism_sentence = "Omeprazole is metabolized by CYP2C19."
        ddi_sentence = "CYP2C19 inhibitors may increase omeprazole exposure."
        records = self._enzyme_evidence(
            "CYP2C19",
            metabolism_sentence + " " + ddi_sentence,
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, metabolism_sentence)


if __name__ == "__main__":
    unittest.main()
