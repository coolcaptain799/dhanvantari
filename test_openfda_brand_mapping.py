import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_fda


class OpenFDABrandMappingTests(unittest.TestCase):
    def test_brand_name_arrays_are_flattened_into_identity(self):
        record = DrugRecord()
        fda = {
            "status": "success",
            "labels": [
                {"brand_name": ["TYLENOL", "TYLENOL EXTRA STRENGTH"]},
                {"brand_name": ["TYLENOL", "PANADOL"]},
            ],
        }

        _populate_fda(record, fda)

        self.assertEqual(
            record.identity["brand_names"],
            ["TYLENOL", "TYLENOL EXTRA STRENGTH", "PANADOL"],
        )
        self.assertTrue(
            all(isinstance(name, str) for name in record.identity["brand_names"])
        )

    def test_single_string_brand_name_is_supported(self):
        record = DrugRecord()
        fda = {"status": "success", "labels": [{"brand_name": "TYLENOL"}]}

        _populate_fda(record, fda)

        self.assertEqual(record.identity["brand_names"], ["TYLENOL"])

    def test_existing_brand_names_are_preserved_and_deduplicated(self):
        record = DrugRecord()
        record.identity["brand_names"] = ["PANADOL"]
        fda = {"status": "success", "labels": [{"brand_name": ["PANADOL", "TYLENOL"]}]}

        _populate_fda(record, fda)

        self.assertEqual(record.identity["brand_names"], ["PANADOL", "TYLENOL"])


if __name__ == "__main__":
    unittest.main()

class OpenFDAMultiLabelContextTests(unittest.TestCase):
    def test_multiple_product_labels_are_preserved_without_mixing_clinical_text(self):
        record = DrugRecord()
        fda = {
            "status": "success",
            "labels": [
                {
                    "brand_name": ["BRAND A"],
                    "route": ["ORAL"],
                    "indications_and_usage": ["Indication for product A"],
                    "dosage_and_administration": ["Dose for product A"],
                    "warnings": ["Warning for product A"],
                    "product_ndc": ["11111-111"],
                },
                {
                    "brand_name": ["BRAND B"],
                    "route": ["TOPICAL"],
                    "indications_and_usage": ["Indication for product B"],
                    "dosage_and_administration": ["Dose for product B"],
                    "warnings": ["Warning for product B"],
                    "product_ndc": ["22222-222"],
                },
            ],
        }

        _populate_fda(record, fda)

        self.assertEqual(record.identity["brand_names"], ["BRAND A", "BRAND B"])
        self.assertIsNone(record.identity["route"])
        self.assertEqual(record.clinical_information["indications"], [])
        self.assertEqual(record.clinical_information["administration_instructions"], [])
        self.assertEqual(record.clinical_information["warnings"], [])
        self.assertEqual(
            record.evidence["openfda_mapping_status"],
            "product_specific_labels_preserved_not_merged",
        )
        self.assertEqual(len(record.evidence["openfda_label_records"]), 2)
        self.assertEqual(
            record.evidence["openfda_label_records"][1]["product_ndc"],
            ["22222-222"],
        )

    def test_single_product_label_still_populates_clinical_fields(self):
        record = DrugRecord()
        fda = {
            "status": "success",
            "labels": [{
                "brand_name": ["BRAND A"],
                "route": ["ORAL"],
                "indications_and_usage": ["Indication for product A"],
            }],
        }

        _populate_fda(record, fda)

        self.assertEqual(record.identity["route"], "ORAL")
        self.assertEqual(
            record.clinical_information["indications"],
            ["Indication for product A"],
        )
        self.assertEqual(len(record.evidence["openfda_label_records"]), 1)
