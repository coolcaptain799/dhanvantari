"""Regression checks for the source-traceable partial ibuprofen profile."""
import json
import unittest
from pathlib import Path

from engine.scientific_integrity import audit_scientific_integrity


PROFILE_PATH = Path(__file__).resolve().parent / "ibuprofen_live_profile.json"


class IbuprofenProfileIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        cls.audit = audit_scientific_integrity(cls.profile, "ibuprofen_live_profile.json")

    def test_canonical_identity_and_cross_database_identifiers(self):
        identity = self.profile["identity"]
        self.assertEqual(self.profile["schema_version"], "2.0")
        self.assertEqual(self.profile["profile_type"], "active_ingredient")
        self.assertEqual(identity["generic_name"], "ibuprofen")
        self.assertEqual(identity["ingredient_rxnorm_id"], "5640")
        self.assertEqual(identity["other_identifiers"]["pubchem_cid"], "3672")

    def test_profile_is_partial_and_does_not_claim_validated_admet(self):
        self.assertTrue(self.audit["structurally_valid"])
        self.assertEqual(self.profile["admet"]["prediction_status"], "not_assessed")
        self.assertEqual(self.profile["special_populations"]["lactation"], None)
        self.assertEqual(self.profile["special_populations"]["hepatic"], None)
        self.assertFalse(self.audit["scientific_validity_assessed"])

    def test_numeric_pk_claims_preserve_source_and_study_context(self):
        records = self.audit["evidence_records"]
        numeric = [item for item in records if item["numeric_context_gaps"]]
        self.assertEqual(numeric, [])
        self.assertGreaterEqual(self.audit["traceable_evidence_count"], 3)

    def test_label_specific_population_findings_are_not_universalized(self):
        pregnancy = self.profile["special_populations"]["pregnancy"]
        pediatric = self.profile["special_populations"]["pediatric"]
        self.assertEqual(pregnancy["status"], "evidence_limited")
        self.assertEqual(pediatric["status"], "evidence_limited")
        self.assertIn("not be generalized", pediatric["records"][0]["value"])
        self.assertIn("around 30 weeks", pregnancy["records"][0]["value"])

    def test_unknown_domains_remain_unknown(self):
        self.assertIsNone(self.profile["special_populations"]["lactation"])
        self.assertIsNone(self.profile["special_populations"]["hepatic"])
        self.assertEqual(self.profile["mechanism_pathway"]["status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
