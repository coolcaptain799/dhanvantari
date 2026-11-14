import unittest

from database.drug_record import DrugRecord


class DrugProfileSchemaV2Tests(unittest.TestCase):
    def setUp(self):
        self.record = DrugRecord()

    def test_profile_is_versioned_and_generic_first(self):
        data = self.record.to_dict()
        self.assertEqual(data["schema_version"], "2.0")
        self.assertEqual(data["profile_type"], "active_ingredient")
        self.assertIn("generic_name", data["identity"])

    def test_physical_and_physicochemical_domains_exist(self):
        data = self.record.to_dict()
        self.assertIn("melting_point", data["physical_properties"])
        self.assertIn("solubility", data["physical_properties"])
        self.assertIn("pka", data["physicochemical_properties"])
        self.assertIn("logp", data["physicochemical_properties"])

    def test_admet_and_toxicology_domains_are_separate(self):
        data = self.record.to_dict()
        self.assertEqual(data["admet"]["prediction_status"], "not_assessed")
        self.assertIn("hepatotoxicity", data["admet"]["toxicity"])
        self.assertIn("genotoxicity", data["admet"]["toxicity"])

    def test_mechanism_pathway_supports_evidence_linked_scales(self):
        pathway = self.record.to_dict()["mechanism_pathway"]
        self.assertIn("molecular", pathway["biological_scales"])
        self.assertIn("whole_body", pathway["biological_scales"])
        self.assertEqual(pathway["visualization_policy"], "render_only_evidence_supported_relationships")

    def test_educational_visualization_contract_exists_without_claiming_animation(self):
        education = self.record.to_dict()["educational"]
        self.assertIn("student_learning_objectives", education)
        self.assertIn("public_learning_objectives", education)
        self.assertEqual(education["visualization_assets"]["animation_status"], "not_implemented")

    def test_existing_profile_domains_are_preserved(self):
        data = self.record.to_dict()
        for key in ("chemistry", "classification", "clinical_information", "pharmacology", "interactions", "safety", "evidence"):
            self.assertIn(key, data)

    def test_missing_measurements_remain_null_not_zero(self):
        data = self.record.to_dict()
        self.assertIsNone(data["physical_properties"]["melting_point"])
        self.assertIsNone(data["physicochemical_properties"]["logp"])


if __name__ == "__main__":
    unittest.main()
