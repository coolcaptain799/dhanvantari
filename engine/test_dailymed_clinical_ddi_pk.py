
import unittest

from engine.dailymed_clinical_ddi_pk import (
    extract_dailymed_clinical_pk_evidence,
    _parse_ratio,
)

COMBINED_CAPTION = (
    "Table 6. Change in Pharmacokinetics of the Combined "
    "Exposure of Abrocitinib and its Two Active Metabolites "
    "(M1 and M2) in the Presence of Concomitant Drugs"
)


class TestDailyMedClinicalPK(unittest.TestCase):

    def build_spl_xml(
        self,
        cmax_ratio,
        auc_ratio,
        caption=None
    ):
        caption_xml = (
            f"<caption>{caption}</caption>"
            if caption is not None
            else ""
        )

        return f"""
        <document>
            <table>
                {caption_xml}
                <tr>
                    <td>Concomitant Drugs</td>
                    <td>Dosage Regimen of Concomitant Drug</td>
                    <td>Dose of Abrocitinib</td>
                    <td>Ratio</td>
                </tr>
                <tr>
                    <td>Cmax,u</td>
                    <td>AUCinf,u</td>
                </tr>
                <tr>
                    <td>Test inhibitor: TestDrug</td>
                    <td>100 mg once daily</td>
                    <td>200 mg</td>
                    <td>{cmax_ratio}</td>
                    <td>{auc_ratio}</td>
                </tr>
            </table>
        </document>
        """

    def extract(
        self,
        cmax_ratio,
        auc_ratio,
        caption=COMBINED_CAPTION
    ):
        xml = self.build_spl_xml(
            cmax_ratio,
            auc_ratio,
            caption
        )

        return extract_dailymed_clinical_pk_evidence(
            raw_xml=xml,
            perpetrator_drug="TestDrug",
            affected_drug="abrocitinib",
        )

    def test_ratios_above_one_are_increased(self):
        result = self.extract(
            "1.25 (1.10-1.40)",
            "1.80 (1.60-2.00)",
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["evidence_count"], 2)

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["direction"],
                "increased",
            )

    def test_ratios_below_one_are_decreased(self):
        result = self.extract(
            "0.69 (0.50-0.94)",
            "0.44 (0.41-0.47)",
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["evidence_count"], 2)

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["direction"],
                "decreased",
            )

    def test_ratio_equal_to_one_is_unchanged(self):
        result = self.extract(
            "1.00 (0.90-1.10)",
            "1.00 (0.95-1.05)",
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["evidence_count"], 2)

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["direction"],
                "unchanged",
            )

    def test_different_endpoints_can_have_different_directions(self):
        result = self.extract(
            "1.30 (1.10-1.50)",
            "0.80 (0.70-0.90)",
        )

        records = {
            evidence.evidence["endpoint"]: evidence
            for evidence in result["individual_interactions"]
        }

        self.assertEqual(
            records["cmax,u"].evidence["direction"],
            "increased",
        )

        self.assertEqual(
            records["aucinf,u"].evidence["direction"],
            "decreased",
        )

    def test_explicit_combined_caption_assigns_combined_scope(self):
        result = self.extract(
            "1.25 (1.10-1.40)",
            "1.80 (1.60-2.00)",
        )

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["analyte_scope"],
                "combined_unbound_abrocitinib_active_metabolites",
            )

    def test_missing_caption_returns_unknown_scope(self):
        result = self.extract(
            "1.25 (1.10-1.40)",
            "1.80 (1.60-2.00)",
            caption=None,
        )

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["analyte_scope"],
                "unknown",
            )

    def test_explicit_parent_only_caption_assigns_parent_scope(self):
        result = self.extract(
            "1.25 (1.10-1.40)",
            "1.80 (1.60-2.00)",
            caption="Change in pharmacokinetics of the parent drug only",
        )

        for evidence in result["individual_interactions"]:
            self.assertEqual(
                evidence.evidence["analyte_scope"],
                "parent_drug",
            )

    def test_parse_ratio_accepts_unicode_en_dash(self):
        result = _parse_ratio("1.91 (1.74–2.10)")
        self.assertIsNotNone(result)
        self.assertEqual(result["value"], 1.91)

    def test_parse_ratio_accepts_unicode_em_dash(self):
        result = _parse_ratio("1.91 (1.74—2.10)")
        self.assertIsNotNone(result)

    def test_parse_ratio_rejects_invalid_confidence_interval(self):
        self.assertIsNone(_parse_ratio("1.91 (2.10–1.74)"))
        self.assertIsNone(_parse_ratio("2.50 (1.74–2.10)"))
        self.assertIsNone(_parse_ratio("1.91 (invalid)"))

    def test_parse_ratio_rejects_non_string(self):
        self.assertIsNone(_parse_ratio(None))

if __name__ == "__main__":
    unittest.main()
