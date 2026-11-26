import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path

from database.profile_repository import (
    save_profile,
    get_profile,
    get_profiles_by_identity,
    get_profile_by_identity,
)


class ProfileRepositoryTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_dhanvantari.db"

        schema_path = Path(__file__).resolve().parent / "schema.sql"

        with closing(sqlite3.connect(self.db_path)) as connection:
            connection.executescript(schema_path.read_text(encoding="utf-8"))
            connection.commit()

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_profile(self, absorption, profile_type="active_ingredient"):
        return {
            "schema_version": "2.0",
            "profile_type": profile_type,
            "identity": {"generic_name": "Test Medicine"},
            "pharmacology": {
                "pharmacokinetics": {"absorption": absorption}
            },
            "evidence": {"sources": ["Test source"]},
        }

    def save_ingredient(self, name="Test Medicine", rxnorm_id="TEST123", cid="111"):
        return save_profile(
            self.make_profile("Ingredient absorption"),
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name=name,
            ingredient_rxnorm_id=rxnorm_id,
            pubchem_cid=cid,
            db_path=self.db_path,
        )

    def save_product(self, name="Test Medicine 10 mg", product_id="PRODUCT123"):
        return save_profile(
            self.make_profile("Product absorption", profile_type="product"),
            profile_type="product",
            resolution_scope="single_ingredient_product",
            canonical_name=name,
            product_rxnorm_id=product_id,
            db_path=self.db_path,
        )

    def test_save_and_retrieve_profile(self):
        profile = self.make_profile("Initial absorption data")

        profile_id = save_profile(
            profile,
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name="Test Medicine",
            ingredient_rxnorm_id="TEST123",
            db_path=self.db_path,
        )

        retrieved = get_profile(profile_id, db_path=self.db_path)

        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved["profile"], profile)
        self.assertEqual(retrieved["canonical_name"], "Test Medicine")
        self.assertEqual(retrieved["ingredient_rxnorm_id"], "TEST123")
        self.assertIsNone(retrieved["product_rxnorm_id"])

    def test_database_round_trip_preserves_mirrored_structured_mechanism_evidence(self):
        profile = self.make_profile("Initial absorption data")
        mechanism = {
            "mechanism_of_action": "Cyclooxygenase inhibitor",
            "source": "ChEMBL",
            "evidence_type": "curated",
            "molecule_chembl_id": "CHEMBL112",
            "target": {"chembl_id": "CHEMBL3253"},
            "mechanism_refs": [
                {"ref_type": "PubMed", "ref_id": "12660052"}
            ],
        }
        profile["pharmacology"].update({
            "mechanism_of_action": {
                "evidence": [mechanism],
                "target_mechanism_evidence": [mechanism],
                "source_results": {
                    "ChEMBL": {"mechanisms": [mechanism]}
                },
            },
            "pharmacodynamics": {
                "moa_source_results": {
                    "ChEMBL": {"mechanisms": [mechanism]}
                }
            },
        })

        profile_id = save_profile(
            profile,
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name="Test Medicine",
            ingredient_rxnorm_id="TEST123",
            db_path=self.db_path,
        )
        retrieved = get_profile(profile_id, db_path=self.db_path)

        self.assertEqual(retrieved["profile"], profile)
        stored_pharmacology = retrieved["profile"]["pharmacology"]
        self.assertEqual(
            stored_pharmacology["mechanism_of_action"]["source_results"]["ChEMBL"]["mechanisms"][0]["target"]["chembl_id"],
            "CHEMBL3253",
        )
        self.assertEqual(
            stored_pharmacology["pharmacodynamics"]["moa_source_results"]["ChEMBL"]["mechanisms"][0]["mechanism_refs"][0]["ref_id"],
            "12660052",
        )
        self.assertEqual(
            stored_pharmacology["mechanism_of_action"]["evidence"],
            stored_pharmacology["mechanism_of_action"]["target_mechanism_evidence"],
        )

    def test_updating_same_profile_does_not_create_duplicate(self):
        original_profile = self.make_profile("Initial absorption data")

        profile_id = save_profile(
            original_profile,
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name="Test Medicine",
            ingredient_rxnorm_id="TEST123",
            db_path=self.db_path,
        )

        updated_profile = self.make_profile("Updated absorption data")

        updated_id = save_profile(
            updated_profile,
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name="Test Medicine",
            ingredient_rxnorm_id="TEST123",
            profile_id=profile_id,
            db_path=self.db_path,
        )

        self.assertEqual(updated_id, profile_id)
        retrieved = get_profile(profile_id, db_path=self.db_path)
        self.assertEqual(
            retrieved["profile"]["pharmacology"]["pharmacokinetics"]["absorption"],
            "Updated absorption data",
        )

        with closing(sqlite3.connect(self.db_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM medicine_profiles").fetchone()[0]
        self.assertEqual(count, 1)

    def test_invalid_update_preserves_existing_profile(self):
        original_profile = self.make_profile("Original valid data")

        profile_id = save_profile(
            original_profile,
            profile_type="active_ingredient",
            resolution_scope="ingredient",
            canonical_name="Test Medicine",
            ingredient_rxnorm_id="TEST123",
            db_path=self.db_path,
        )

        invalid_profile = {"identity": {"generic_name": "Test Medicine"}}

        with self.assertRaises(ValueError):
            save_profile(
                invalid_profile,
                profile_type="active_ingredient",
                resolution_scope="ingredient",
                canonical_name="Test Medicine",
                profile_id=profile_id,
                db_path=self.db_path,
            )

        retrieved = get_profile(profile_id, db_path=self.db_path)
        self.assertEqual(retrieved["profile"], original_profile)

    def test_lookup_ingredient_by_rxnorm_id(self):
        profile_id = self.save_ingredient()

        result = get_profile_by_identity(
            profile_type="active_ingredient",
            ingredient_rxnorm_id="TEST123",
            db_path=self.db_path,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["profile_id"], profile_id)
        self.assertEqual(result["profile_type"], "active_ingredient")

    def test_lookup_ingredient_by_pubchem_cid(self):
        profile_id = self.save_ingredient()

        result = get_profile_by_identity(
            profile_type="active_ingredient",
            pubchem_cid=111,
            db_path=self.db_path,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["profile_id"], profile_id)

    def test_lookup_product_by_product_rxnorm_id(self):
        profile_id = self.save_product()

        result = get_profile_by_identity(
            profile_type="product",
            product_rxnorm_id="PRODUCT123",
            db_path=self.db_path,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["profile_id"], profile_id)
        self.assertEqual(result["profile_type"], "product")

    def test_rejects_cross_type_identifier_misuse(self):
        with self.assertRaises(ValueError):
            get_profiles_by_identity(
                profile_type="active_ingredient",
                product_rxnorm_id="PRODUCT123",
                db_path=self.db_path,
            )

        with self.assertRaises(ValueError):
            get_profiles_by_identity(
                profile_type="product",
                ingredient_rxnorm_id="TEST123",
                db_path=self.db_path,
            )

        with self.assertRaises(ValueError):
            get_profiles_by_identity(
                profile_type="product",
                pubchem_cid="111",
                db_path=self.db_path,
            )

    def test_name_fallback_is_normalized_and_type_scoped(self):
        ingredient_id = self.save_ingredient(name="  Test   Medicine ")
        product_id = self.save_product(name="Test Medicine")

        ingredient_result = get_profile_by_identity(
            profile_type="active_ingredient",
            canonical_name="test medicine",
            db_path=self.db_path,
        )
        product_result = get_profile_by_identity(
            profile_type="product",
            canonical_name=" TEST MEDICINE ",
            db_path=self.db_path,
        )

        self.assertEqual(ingredient_result["profile_id"], ingredient_id)
        self.assertEqual(product_result["profile_id"], product_id)

    def test_ambiguous_identity_returns_no_single_profile(self):
        first_id = self.save_ingredient(name="Test Medicine", rxnorm_id=None, cid=None)
        second_id = self.save_ingredient(name="Test Medicine", rxnorm_id=None, cid=None)

        matches = get_profiles_by_identity(
            profile_type="active_ingredient",
            canonical_name="Test Medicine",
            db_path=self.db_path,
        )
        single = get_profile_by_identity(
            profile_type="active_ingredient",
            canonical_name="Test Medicine",
            db_path=self.db_path,
        )

        self.assertEqual({item["profile_id"] for item in matches}, {first_id, second_id})
        self.assertIsNone(single)

    def test_multiple_identifiers_must_match_same_profile(self):
        self.save_ingredient(rxnorm_id="RX-A", cid="CID-A")
        self.save_ingredient(name="Other Medicine", rxnorm_id="RX-B", cid="CID-B")

        result = get_profile_by_identity(
            profile_type="active_ingredient",
            ingredient_rxnorm_id="RX-A",
            pubchem_cid="CID-B",
            db_path=self.db_path,
        )

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
