import json
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path
from tools.audit_medicine_catalog import audit_catalog

class MedicineCatalogAuditTests(unittest.TestCase):
    def test_inventory_includes_json_and_database_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample_profile.json").write_text(json.dumps({
                "schema_version": "2.0", "profile_type": "active_ingredient",
                "identity": {"generic_name": "example", "ingredient_rxnorm_id": "1"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {"pregnancy": None}
            }), encoding="utf-8")
            db = root / "test.db"
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE medicine_profiles (profile_id TEXT, profile_type TEXT, canonical_name TEXT, profile_json TEXT)")
                conn.execute("INSERT INTO medicine_profiles VALUES (?, ?, ?, ?)", ("p1", "active_ingredient", "example2", json.dumps({
                    "schema_version": "2.0", "profile_type": "active_ingredient",
                    "identity": {"generic_name": "example2", "ingredient_rxnorm_id": "2"},
                    "admet": {"prediction_status": "not_assessed"}, "special_populations": {"pregnancy": None}
                })))
                conn.commit()
            result = audit_catalog(root, db)
            self.assertEqual(result["profile_count"], 2)
            self.assertEqual(result["valid_profile_count"], 2)
            self.assertEqual(result["invalid_profile_count"], 0)

    def test_database_identity_columns_are_checked_against_profile_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "test.db"
            profile = {
                "schema_version": "2.0", "profile_type": "active_ingredient",
                "identity": {"generic_name": "ibuprofen", "ingredient_rxnorm_id": "5640",
                             "product_rxnorm_id": None},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {"pregnancy": None},
            }
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE medicine_profiles (profile_id TEXT, profile_type TEXT, canonical_name TEXT, normalized_name TEXT, ingredient_rxnorm_id TEXT, product_rxnorm_id TEXT, pubchem_cid TEXT, profile_json TEXT)")
                conn.execute("INSERT INTO medicine_profiles VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             ("p1", "active_ingredient", "ibuprofen", "wrong-name", "999", None, None, json.dumps(profile)))
                conn.commit()
            result = audit_catalog(root, db)
            item = next(row for row in result["profiles"] if row["source"] == "database:p1")
            self.assertFalse(item["valid"])
            self.assertIn("database_normalized_name_mismatch", item["issues"])
            self.assertIn("database_ingredient_rxnorm_id_mismatch", item["issues"])

    def test_missing_unknown_fields_are_not_filled_or_marked_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = {"schema_version": "2.0", "profile_type": "active_ingredient", "identity": {"generic_name": "x"}, "admet": {"prediction_status": "not_assessed"}, "special_populations": {"pregnancy": None}}
            (root / "x_profile.json").write_text(json.dumps(profile), encoding="utf-8")
            result = audit_catalog(root, root / "missing.db")
            self.assertEqual(result["profiles"][0]["special_population_unassessed"], ["pregnancy", "lactation", "pediatric", "geriatric", "renal", "hepatic"])
            self.assertEqual(profile["special_populations"]["pregnancy"], None)

    def test_pubchem_dataset_record_count_counts_compounds_not_wrapper_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pubchem_ibuprofen_adme.json").write_text(json.dumps({
                "Record": {"RecordNumber": 3672, "RecordTitle": "Ibuprofen"},
                "InformationList": {"Information": []}
            }), encoding="utf-8")
            (root / "pubchem_naproxen_adme.json").write_text(json.dumps({
                "Record": [
                    {"RecordNumber": 156391, "RecordTitle": "Naproxen"},
                    {"RecordNumber": 999999, "RecordTitle": "Other"}
                ]
            }), encoding="utf-8")
            result = audit_catalog(root, root / "missing.db")
            counts = {item["source"]: item["record_count"] for item in result["datasets"]}
            self.assertEqual(counts["pubchem_ibuprofen_adme.json"], 1)
            self.assertEqual(counts["pubchem_naproxen_adme.json"], 2)


    def test_support_states_are_conservative_and_identity_aware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = {
                "schema_version": "2.0",
                "profile_type": "active_ingredient",
                "identity": {"generic_name": "ibuprofen", "ingredient_rxnorm_id": "5640"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {"pregnancy": None},
            }
            (root / "ibuprofen_profile.json").write_text(json.dumps(profile), encoding="utf-8")
            (root / "pubchem_ibuprofen_adme.json").write_text(json.dumps({
                "Record": {"RecordNumber": 3672, "RecordTitle": "Ibuprofen"}
            }), encoding="utf-8")
            (root / "pubchem_naproxen_adme.json").write_text(json.dumps({
                "Record": {"RecordNumber": 156391, "RecordTitle": "Naproxen"}
            }), encoding="utf-8")
            (root / "pubchem_mismatch_adme.json").write_text(json.dumps({
                "Record": {"RecordNumber": 999999, "RecordTitle": "Unrelated Compound"}
            }), encoding="utf-8")

            result = audit_catalog(root, root / "missing.db")
            states = {item["name"]: item["support_state"] for item in result["support_states"]}

            self.assertEqual(states["ibuprofen"], "partial_profile")
            self.assertEqual(states["naproxen"], "dataset_only")
            self.assertEqual(states["mismatch"], "ambiguous_identity")
            self.assertNotIn("complete_profile", result["support_state_counts"])
            self.assertIn("no_verified_source_record", result["support_state_definitions"])

    def test_dataset_identity_requires_exact_normalized_title_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pubchem_met_adme.json").write_text(json.dumps({
                "Record": {"RecordNumber": 999, "RecordTitle": "Metformin"}
            }), encoding="utf-8")
            result = audit_catalog(root, root / "missing.db")
            dataset = result["datasets"][0]
            self.assertFalse(dataset["source_identity_consistent"])
            self.assertEqual(dataset["support_state"], "ambiguous_identity")

    def test_missing_special_population_domains_are_reported_as_unassessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = {
                "schema_version": "2.0",
                "profile_type": "active_ingredient",
                "identity": {"generic_name": "example", "ingredient_rxnorm_id": "1"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {"pregnancy": None},
            }
            (root / "example_profile.json").write_text(json.dumps(profile), encoding="utf-8")
            result = audit_catalog(root, root / "missing.db")
            item = result["profiles"][0]
            self.assertEqual(
                item["special_population_unassessed"],
                ["pregnancy", "lactation", "pediatric", "geriatric", "renal", "hepatic"],
            )
            self.assertIn("admet_not_assessed", item["scientific_coverage_gaps"])
            self.assertFalse(item["scientific_validity_assessed"])

    def test_evidence_traceability_summary_is_exposed_per_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = {
                "schema_version": "2.0",
                "profile_type": "active_ingredient",
                "identity": {"generic_name": "example", "ingredient_rxnorm_id": "1"},
                "admet": {"prediction_status": "not_assessed"},
                "special_populations": {},
                "chemistry": {"molecular_weight": [{
                    "value": 151.16, "source": "PubChem",
                    "evidence_type": "computed_descriptor",
                    "evidence": {"source_id": "CID:1983"},
                }]},
            }
            (root / "example_profile.json").write_text(json.dumps(profile), encoding="utf-8")
            result = audit_catalog(root, root / "missing.db")
            item = result["profiles"][0]
            self.assertEqual(item["evidence_record_count"], 1)
            self.assertEqual(item["traceable_evidence_count"], 1)
            self.assertIn("traceable_metadata_present", item["evidence_status_counts"])
            self.assertFalse(item["scientific_validity_assessed"])

if __name__ == "__main__": unittest.main()
