import unittest

from engine.clinical_ddi_evidence_attribution import attribute_pairwise_dailymed_evidence


class TestDailyMedEvidenceAttribution(unittest.TestCase):
    def test_exact_named_cyp_partner_is_mechanistic_not_confirmed_ddi(self):
        partners = {
            "perpetrator": {
                "status": "success",
                "individual_interactions": [{
                    "value": "fluconazole",
                    "evidence": {
                        "interacting_drug": "fluconazole",
                        "interaction_type": "inhibitor",
                        "enzyme": "CYP3A4",
                        "section": "7.1 Drug Interactions",
                        "statement": "Fluconazole is a moderate CYP3A4 inhibitor.",
                        "set_id": "label-123",
                    },
                }],
            },
            "affected": {"status": "no_ddi_evidence"},
        }
        result = attribute_pairwise_dailymed_evidence(partners, "abrocitinib", "fluconazole")
        item = result["partners"]["perpetrator"]["evidence"][0]
        self.assertEqual(item["category"], "partner_specific_cyp_mechanism")
        self.assertTrue(item["partner_name_match"])
        self.assertEqual(item["source_provenance"]["set_id"], "label-123")
        self.assertEqual(result["pairwise_conclusion"], "not_established")

    def test_partial_name_does_not_match(self):
        partners = {
            "perpetrator": {"individual_interactions": [{
                "value": "fluconazole-related compound",
                "evidence": {"interacting_drug": "fluconazole-related compound"},
            }]},
            "affected": {},
        }
        result = attribute_pairwise_dailymed_evidence(partners, "drug-a", "fluconazole")
        self.assertFalse(result["partners"]["perpetrator"]["evidence"][0]["partner_name_match"])

    def test_general_section_is_not_pair_specific(self):
        partners = {
            "perpetrator": {"sections": [{"value": "Avoid strong CYP3A4 inhibitors."}]},
            "affected": {},
        }
        result = attribute_pairwise_dailymed_evidence(partners, "drug-a", "fluconazole")
        self.assertEqual(result["partners"]["perpetrator"]["evidence"][0]["category"], "general_ddi_section_context")

    def test_explicit_partner_mention_in_section_is_flagged_for_review(self):
        partners = {
            "perpetrator": {"sections": [{"value": "Co-administration with fluconazole increased exposure."}]},
            "affected": {},
        }
        result = attribute_pairwise_dailymed_evidence(partners, "drug-a", "fluconazole")
        item = result["partners"]["perpetrator"]["evidence"][0]
        self.assertEqual(item["category"], "partner_named_in_label_section")
        self.assertTrue(item["partner_name_match"])
        self.assertEqual(result["pairwise_conclusion"], "not_established")

    def test_cyp_table_is_general_pathway_information(self):
        partners = {
            "perpetrator": {"cyp450_interactions": [{"value": "CYP3A4", "evidence": {"enzyme": "CYP3A4"}}]},
            "affected": {},
        }
        result = attribute_pairwise_dailymed_evidence(partners, "drug-a", "fluconazole")
        self.assertEqual(result["partners"]["perpetrator"]["evidence"][0]["category"], "general_cyp_pathway_information")


if __name__ == "__main__":
    unittest.main()
