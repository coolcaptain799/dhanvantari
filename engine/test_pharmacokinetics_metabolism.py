import unittest

from engine.pharmacokinetics import (
    _extract_metabolism,
    _is_metabolic_pathway,
    _sentence_list,
)


class TestPharmacokineticsMetabolism(unittest.TestCase):
    def setUp(self):
        self.sentences = [
            "Acetaminophen is primarily metabolized in the liver by first-order kinetics and involves three principal separate pathways: conjugation with glucuronide, conjugation with sulfate, and oxidation via the cytochrome P450 enzyme pathway, primarily CYP2E1, to form a reactive intermediate metabolite (N-acetyl-p-benzoquinone imine or NAPQI).",
            "With therapeutic doses, NAPQI undergoes rapid conjugation with glutathione and is then further metabolized to form cysteine and mercapturic acid conjugates.",
        ]

    def test_pathways_are_specific_transformations(self):
        result = _extract_metabolism(self.sentences)
        self.assertEqual(result["metabolic_pathways"], ["glucuronide conjugation", "sulfate conjugation", "oxidation", "glutathione conjugation"])

    def test_metabolites_are_extracted_as_entities(self):
        result = _extract_metabolism(self.sentences)
        self.assertEqual(result["metabolites"], ["NAPQI (N-acetyl-p-benzoquinone imine)", "cysteine conjugates", "mercapturic acid conjugates"])

    def test_enzyme_is_separated_from_pathways(self):
        result = _extract_metabolism(self.sentences)
        self.assertEqual(result["metabolizing_enzymes"], ["CYP2E1"])
        self.assertNotIn("CYP2E1", result["metabolic_pathways"])

    def test_original_source_sentences_are_preserved(self):
        result = _extract_metabolism(self.sentences)
        self.assertEqual(result["other_information"], self.sentences)

    def test_enzyme_only_sentence_is_not_a_pathway(self):
        self.assertFalse(_is_metabolic_pathway("CYP2E1 is the principal enzyme involved."))

    def test_generic_metabolism_sentence_is_not_a_pathway(self):
        self.assertFalse(_is_metabolic_pathway("The drug undergoes metabolism in the liver."))

    def test_explicit_oxidation_is_a_pathway(self):
        self.assertTrue(_is_metabolic_pathway("The drug undergoes oxidation in the liver."))

    def test_warfarin_abbreviated_cyp_identifiers_are_expanded(self):
        source = (
            "Warfarin is stereoselectively metabolized by hepatic cytochrome "
            "P-450 (CYP450) microsomal enzymes. The CYP450 isozymes involved "
            "in the metabolism of warfarin include CYP2C9, 2C19, 2C8, "
            "2C18, 1A2, and 3A4."
        )
        result = _extract_metabolism(_sentence_list(source))
        self.assertEqual(
            result["metabolizing_enzymes"],
            ["CYP450", "CYP2C9", "CYP2C19", "CYP2C8", "CYP2C18", "CYP1A2", "CYP3A4"],
        )

    def test_ddi_only_cyp_is_not_added_as_subject_metabolizing_enzyme(self):
        source = "Warfarin is metabolized by CYP2C9. CYP3A4 inhibitors increase warfarin exposure."
        result = _extract_metabolism(_sentence_list(source))
        self.assertEqual(result["metabolizing_enzymes"], ["CYP2C9"])

    def test_abrocitinib_cyp_profile_is_preserved(self):
        source = (
            "The metabolism of abrocitinib is mediated by multiple CYP "
            "enzymes, CYP2C19 (~53%), CYP2C9 (~30%), CYP3A4 (~11%) "
            "and CYP2B6 (~6%)."
        )
        result = _extract_metabolism(_sentence_list(source))
        self.assertEqual(
            result["metabolizing_enzymes"],
            ["CYP2C19", "CYP2C9", "CYP3A4", "CYP2B6"],
        )


if __name__ == "__main__":
    unittest.main()
