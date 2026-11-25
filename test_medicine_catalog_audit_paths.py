from pathlib import Path
import unittest
from tools.audit_medicine_catalog import ROOT, audit_catalog

class MedicineCatalogAuditPathTests(unittest.TestCase):
    def test_tools_script_resolves_project_root(self):
        self.assertEqual(ROOT.name, "Dhanvantari")
        self.assertTrue((ROOT / "engine").is_dir())
        self.assertTrue((ROOT / "data").is_dir())

    def test_inventory_separates_datasets_from_profiles(self):
        result = audit_catalog(ROOT)
        self.assertIn("datasets", result)
        self.assertGreaterEqual(result["dataset_count"], 1)
        self.assertIn("database_inventory", result)
        self.assertIn("limitations", result)

    def test_pubchem_dataset_identity_and_profile_coverage_are_explicit(self):
        result = audit_catalog(ROOT)
        self.assertEqual(result["dataset_count"], 10)
        self.assertTrue(all(item["pubchem_cid"] for item in result["datasets"]))
        self.assertTrue(all(item["source_identity_consistent"] for item in result["datasets"]))
        covered = {item["filename_identity"] for item in result["datasets"]
                   if item["profile_coverage"] == "profile_present"}
        dataset_only = {item["filename_identity"] for item in result["datasets"]
                        if item["profile_coverage"] == "dataset_only_no_profile"}
        # Fresh CI checkouts do not contain the developer-local SQLite database.\n        # Only the committed acetaminophen profile JSON is guaranteed here.\n        self.assertEqual(covered, {"acetaminophen", "ibuprofen"})
        self.assertEqual(len(dataset_only), 8)

if __name__ == "__main__":
    unittest.main()
