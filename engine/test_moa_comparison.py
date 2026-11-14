import unittest
from types import SimpleNamespace

from engine.moa_comparison import (
    DIRECT_CONCORDANCE,
    NO_DIRECT_MATCH,
    compare_moa_evidence,
)


def chembl(action="inhibitor", target_name="Tyrosine-protein kinase JAK1",
           target_id="CHEMBL2835"):
    return {
        "mechanisms": [{
            "action_type": action,
            "target_chembl_id": target_id,
            "target": {
                "target_chembl_id": target_id,
                "preferred_name": target_name,
                "target_type": "SINGLE PROTEIN",
            },
        }]
    }


def evidence(text):
    return SimpleNamespace(value=text)


class MoAComparisonTests(unittest.TestCase):
    def test_explicit_target_and_action_match_is_direct_concordance(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Abrocitinib inhibits JAK1.")]},
            chembl=chembl(),
        )
        item = report["comparisons"][0]
        self.assertEqual(item["comparison"], DIRECT_CONCORDANCE)
        self.assertTrue(item["target_match"])
        self.assertTrue(item["action_match"])
        self.assertEqual(item["chembl_target_id"], "CHEMBL2835")

    def test_target_match_without_action_match_is_not_concordance(self):
        report = compare_moa_evidence(
            dailymed={"mechanisms": [evidence("Abrocitinib binds JAK1.") ]},
            chembl=chembl(),
        )
        item = report["comparisons"][0]
        self.assertEqual(item["comparison"], NO_DIRECT_MATCH)
        self.assertTrue(item["target_match"])
        self.assertFalse(item["action_match"])

    def test_action_match_without_target_match_is_not_concordance(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Abrocitinib inhibits JAK2.")]},
            chembl=chembl(),
        )
        item = report["comparisons"][0]
        self.assertEqual(item["comparison"], NO_DIRECT_MATCH)
        self.assertFalse(item["target_match"])
        self.assertTrue(item["action_match"])

    def test_different_action_does_not_match(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Abrocitinib activates JAK1.")]},
            chembl=chembl(action="inhibitor"),
        )
        self.assertEqual(report["comparisons"][0]["comparison"], NO_DIRECT_MATCH)

    def test_both_sources_are_compared_independently(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Inhibits JAK1")]},
            dailymed={"mechanisms": [evidence("JAK1 inhibition observed")]},
            chembl=chembl(),
        )
        self.assertEqual(report["comparison_count"], 2)
        self.assertEqual(
            {item["source"] for item in report["comparisons"]},
            {"PubChem", "DailyMed"},
        )

    def test_no_chembl_mechanism_returns_no_comparable_evidence(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Inhibits JAK1")]},
            chembl={"mechanisms": []},
        )
        self.assertEqual(report["status"], "no_comparable_evidence")
        self.assertEqual(report["comparison_count"], 0)

    def test_absent_pubchem_and_dailymed_is_handled(self):
        report = compare_moa_evidence(chembl=chembl())
        self.assertEqual(report["status"], "no_comparable_evidence")

    def test_missing_target_name_never_creates_concordance(self):
        mechanism = chembl()
        mechanism["mechanisms"][0]["target"]["preferred_name"] = None
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("Inhibits JAK1")]},
            chembl=mechanism,
        )
        self.assertEqual(report["comparisons"][0]["comparison"], NO_DIRECT_MATCH)

    def test_no_direct_match_is_not_reported_as_contradiction(self):
        report = compare_moa_evidence(
            pubchem={"mechanisms": [evidence("May alter cellular signaling")]},
            chembl=chembl(),
        )
        item = report["comparisons"][0]
        self.assertEqual(item["comparison"], NO_DIRECT_MATCH)
        self.assertIn("not evidence of contradiction", item["interpretation"])
        self.assertEqual(
            report["interpretation_policy"]["automatic_contradiction_detection"],
            "not_performed",
        )

    def test_traceability_fields_are_retained(self):
        report = compare_moa_evidence(
            dailymed={"mechanisms": [evidence("Inhibits JAK1")]},
            chembl=chembl(),
        )
        item = report["comparisons"][0]
        self.assertEqual(item["source_evidence_value"], "Inhibits JAK1")
        self.assertEqual(item["comparison_source"], "ChEMBL")
        self.assertEqual(item["chembl_action_type"], "inhibitor")
        self.assertIn("reasons", item)


if __name__ == "__main__":
    unittest.main()
