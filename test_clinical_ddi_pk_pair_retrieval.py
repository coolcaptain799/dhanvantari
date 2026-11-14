import unittest
from unittest.mock import patch

from engine.adme_evidence import ADMEEvidence
from engine.clinical_ddi_retrieval import retrieve_dailymed_ddi_evidence
from engine.clinical_ddi_pair_retrieval import retrieve_pair_dailymed_evidence
from engine.dailymed_clinical_ddi_pk import _contains_exact_drug_name


class TestDailyMedPKPairRetrieval(unittest.TestCase):
    @patch("engine.clinical_ddi_retrieval.extract_dailymed_clinical_pk_evidence")
    @patch("engine.clinical_ddi_retrieval.extract_dailymed_ddi_evidence")
    @patch("engine.clinical_ddi_retrieval._retrieve_candidate")
    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_pair_partner_is_passed_to_structured_pk_extractor(
        self, candidates, retrieve, ddi_extract, pk_extract
    ):
        candidates.return_value = {"status": "success", "candidates": [
            {"setid": "SET-ABR", "title": "ABROCITINIB", "combination_product": False}
        ]}
        retrieve.return_value = {
            "status": "success",
            "candidate": {"setid": "SET-ABR", "title": "ABROCITINIB", "ingredient_validation": "single_ingredient"},
            "label": {"data": "<document/>", "label_metadata": {}, "source_url": "https://example.test/label"},
            "sections": {"sections": []},
        }
        ddi_extract.return_value = {
            "status": "no_evidence", "sections": [], "cyp450_interactions": [],
            "individual_interactions": [], "class_level_interactions": [],
        }
        pk_extract.return_value = {
            "status": "success", "evidence_count": 1,
            "individual_interactions": [ADMEEvidence(
                value=1.9, unit="fold", source="DailyMed", source_priority=2,
                evidence_type="regulatory_label", evidence={"endpoint": "aucinf,u"}
            )],
        }

        result = retrieve_dailymed_ddi_evidence("abrocitinib", pair_partner="fluconazole")

        pk_extract.assert_called_once_with(
            raw_xml="<document/>", perpetrator_drug="fluconazole",
            affected_drug="abrocitinib", setid="SET-ABR",
            source_url="https://example.test/label"
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["clinical_pk_evidence_count"], 1)
        self.assertEqual(result["evidence_count"], 1)
        self.assertEqual(result["clinical_pk_evidence"][0]["value"], 1.9)

    def test_structured_pk_extractor_rejects_partial_drug_name_match(self):
        self.assertFalse(_contains_exact_drug_name("Fluconazole-related compound", "fluconazole"))
        self.assertFalse(_contains_exact_drug_name("Not fluconazole", "fluconazolex"))
        self.assertTrue(_contains_exact_drug_name("Test inhibitor: Fluconazole", "fluconazole"))

    @patch("engine.clinical_ddi_retrieval.extract_dailymed_ddi_evidence")
    @patch("engine.clinical_ddi_retrieval._retrieve_candidate")
    @patch("engine.clinical_ddi_retrieval.get_daily_med_candidates")
    def test_live_extractor_path_emits_explicit_fluconazole_pk_ratios(self, candidates, retrieve, ddi_extract):
        caption = (
            "Table 6. Change in Pharmacokinetics of the Combined Exposure of "
            "Abrocitinib and its Two Active Metabolites (M1 and M2) in the Presence of Concomitant Drugs"
        )
        xml = f"""
        <document><table><caption>{caption}</caption>
          <tr><td>Concomitant Drugs</td><td>Dosage Regimen</td><td>Dose of Abrocitinib</td><td>Ratio</td></tr>
          <tr><td>Cmax,u</td><td>AUCinf,u</td></tr>
          <tr><td>Fluconazole</td><td>200 mg once daily</td><td>100 mg</td><td>1.50 (1.20-1.80)</td><td>1.90 (1.60-2.20)</td></tr>
        </table></document>
        """
        candidates.return_value = {"status": "success", "candidates": [
            {"setid": "SET-ABR", "title": "ABROCITINIB", "combination_product": False}
        ]}
        retrieve.return_value = {
            "status": "success",
            "candidate": {"setid": "SET-ABR", "title": "ABROCITINIB", "ingredient_validation": "single_ingredient"},
            "label": {"data": xml, "label_metadata": {}, "source_url": "https://example.test/label"},
            "sections": {"sections": []},
        }
        ddi_extract.return_value = {
            "status": "no_evidence", "sections": [], "cyp450_interactions": [],
            "individual_interactions": [], "class_level_interactions": [],
        }

        result = retrieve_dailymed_ddi_evidence("abrocitinib", pair_partner="fluconazole")
        self.assertEqual(result["clinical_pk_evidence_count"], 2)
        by_endpoint = {record["evidence"]["endpoint"]: record for record in result["clinical_pk_evidence"]}
        self.assertEqual(by_endpoint["cmax,u"]["value"], 1.5)
        self.assertEqual(by_endpoint["aucinf,u"]["value"], 1.9)
        self.assertEqual(by_endpoint["aucinf,u"]["evidence"]["concomitant_drug"], "Fluconazole")
        self.assertEqual(by_endpoint["aucinf,u"]["evidence"]["setid"], "SET-ABR")
        self.assertEqual(by_endpoint["aucinf,u"]["evidence"]["source_url"], "https://example.test/label")

    def test_pair_response_keeps_pk_evidence_separate(self):
        identities = {
            "perpetrator": {"ddi_identity_eligible": True},
            "affected": {"ddi_identity_eligible": True},
        }
        pk_record = {
            "value": 1.9,
            "unit": "fold",
            "evidence": {
                "perpetrator_drug": "fluconazole",
                "affected_drug": "abrocitinib",
                "endpoint": "aucinf,u",
                "confidence_interval": {"lower": 1.6, "upper": 2.2, "confidence_level": 90},
            },
        }
        with patch(
            "engine.clinical_ddi_pair_retrieval.retrieve_dailymed_ddi_evidence",
            side_effect=[
                {"status": "success", "clinical_pk_evidence": [pk_record]},
                {"status": "no_ddi_evidence", "clinical_pk_evidence": []},
            ],
        ):
            result = retrieve_pair_dailymed_evidence(identities, "abrocitinib", "fluconazole")

        self.assertEqual(result["clinical_pk_evidence"]["status"], "found")
        self.assertEqual(result["clinical_pk_evidence"]["evidence_count"], 1)
        self.assertEqual(result["clinical_pk_evidence"]["records"][0]["evidence"]["affected_drug"], "abrocitinib")
        self.assertEqual(result["interpretation_status"], "pairwise_interpretation_pending")


if __name__ == "__main__":
    unittest.main()
