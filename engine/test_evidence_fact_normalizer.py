
import unittest

from engine.evidence_fact_normalizer import (
    normalize_evidence_record,
    normalize_evidence_records,
)


class EvidenceFactNormalizerTests(unittest.TestCase):

    def test_explicit_cyp_inhibitor_is_normalized(self):
        item = {
            "value": "Fluconazole",
            "source": "DailyMed",
            "source_priority": 2,
            "evidence_type": "regulatory_label",
            "evidence": {
                "section": "7.1 Drug Interactions",
                "interacting_drug": "Fluconazole",
                "interaction_type": "inhibitor",
                "enzyme": "CYP2C9",
                "set_id": "spl-123",
                "spl_version": "7",
            },
        }
        result = normalize_evidence_record(item, subject="Abrocitinib")

        self.assertEqual(result["normalization_status"], "normalized_structured")
        self.assertEqual(
            result["fact_id"],
            "ddi_enzyme_interaction:inhibitor:cyp2c9",
        )
        self.assertEqual(result["source_reference"]["spl_version"], "7")

    def test_inducer_is_distinct_from_inhibitor(self):
        item = {
            "value": "Rifampin",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {
                "interacting_drug": "Rifampin",
                "interaction_type": "inducer",
                "enzyme": "CYP3A4",
            },
        }
        result = normalize_evidence_record(item)

        self.assertEqual(result["predicate"], "inducer")
        self.assertNotEqual(
            result["fact_id"],
            "ddi_enzyme_interaction:inhibitor:cyp3a4",
        )

    def test_class_level_ddi(self):
        item = {
            "value": "Certain P-gp substrates",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {
                "interaction_category": "Certain P-gp substrates",
                "clinical_impact": "Increased substrate exposure",
                "intervention": "Monitor",
                "evidence_scope": "class_level",
            },
        }
        result = normalize_evidence_record(item, subject="Abrocitinib")

        self.assertEqual(result["normalization_status"], "normalized_class_level")
        self.assertEqual(
            result["clinical_impact"],
            "Increased substrate exposure",
        )
        self.assertIsNone(result["interacting_drug"])

    def test_moa_narrative_not_guessed(self):
        item = {
            "value": "Abrocitinib inhibits JAK1.",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {"section": "12.1 Mechanism of Action"},
        }
        result = normalize_evidence_record(item)

        self.assertEqual(
            result["normalization_status"],
            "narrative_only_review_required",
        )
        self.assertIsNone(result["fact_id"])
        self.assertIsNone(result["object"])

    def test_unrecognized_record_requires_review(self):
        item = {
            "value": "Some text",
            "source": "PubChem",
            "evidence_type": "curated",
            "evidence": {},
        }
        result = normalize_evidence_record(item)

        self.assertEqual(
            result["normalization_status"],
            "unclassified_review_required",
        )

    def test_input_is_not_modified(self):
        item = {
            "value": "Ketoconazole",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {
                "interacting_drug": "Ketoconazole",
                "interaction_type": "inhibitor",
                "enzyme": "CYP3A4",
            },
        }
        before = repr(item)

        normalize_evidence_record(item)

        self.assertEqual(repr(item), before)

    def test_list_normalization(self):
        records = [
            {
                "value": "A",
                "source": "X",
                "evidence_type": "unknown",
                "evidence": {},
            },
            {
                "value": "B",
                "source": "Y",
                "evidence_type": "unknown",
                "evidence": {},
            },
        ]
        results = normalize_evidence_records(records, subject="Drug")

        self.assertEqual(len(results), 2)
        self.assertTrue(all(x["subject"] == "Drug" for x in results))

    def test_wrong_input_returns_empty(self):
        self.assertEqual(normalize_evidence_records(None), [])

    def test_structured_chembl_moa(self):
        item = {
            "value": "Tyrosine-protein kinase JAK1 inhibitor",
            "source": "ChEMBL",
            "source_priority": 3,
            "evidence_type": "curated",
            "evidence": {
                "action_type": "INHIBITOR",
                "molecule_chembl_id": "CHEMBL3655081",
                "target_chembl_id": "CHEMBL2835",
                "target_name": "Tyrosine-protein kinase JAK1",
                "target_type": "SINGLE PROTEIN",
            },
        }
        result = normalize_evidence_record(item, subject="Abrocitinib")

        self.assertEqual(result["normalization_status"], "normalized_structured")
        self.assertEqual(result["domain"], "mechanism_of_action")
        self.assertEqual(result["predicate"], "inhibitor")
        self.assertEqual(result["target_id"], "CHEMBL2835")
        self.assertEqual(
            result["fact_id"],
            "moa_target_action:inhibitor:chembl2835",
        )

    def test_chembl_moa_missing_target_id_not_normalized(self):
        item = {
            "value": "JAK1 inhibitor",
            "source": "ChEMBL",
            "evidence_type": "curated",
            "evidence": {
                "action_type": "INHIBITOR",
                "target_name": "JAK1",
            },
        }
        result = normalize_evidence_record(item)

        self.assertEqual(
            result["normalization_status"],
            "unclassified_review_required",
        )
        self.assertIsNone(result["fact_id"])

    def test_pubchem_reference_is_preserved_in_source_reference(self):
        references = [
            {"SourceName": "Synthetic test reference"}
        ]

        item = {
            "value": "90 minutes",
            "source": "PubChem",
            "source_priority": 2,
            "evidence_type": "curated",
            "evidence": {
                "source_description": "PubChem PUG-View: Absorption",
                "references": references,
            },
        }

        result = normalize_evidence_record(
            item,
            subject="Acetaminophen",
        )

        self.assertEqual(
            result["source_reference"]["source_description"],
            "PubChem PUG-View: Absorption",
        )
        self.assertEqual(
            result["source_reference"]["references"],
            references,
        )
        self.assertEqual(result["original_evidence"], item["evidence"])

    # ---------------------------------------------------------
    # ADME structural-path normalization tests
    # ---------------------------------------------------------

    def test_all_ten_adme_structural_paths_are_normalized(self):
        adme_paths = {
            "absorption.bioavailability": ("absorption", "bioavailability"),
            "absorption.tmax": ("absorption", "tmax"),
            "absorption.food_effect": ("absorption", "food_effect"),
            "distribution.plasma_protein_binding": (
                "distribution",
                "plasma_protein_binding",
            ),
            "distribution.volume_of_distribution": (
                "distribution",
                "volume_of_distribution",
            ),
            "metabolism.metabolizing_enzymes": (
                "metabolism",
                "metabolizing_enzymes",
            ),
            "elimination.clearance": ("elimination", "clearance"),
            "elimination.renal_excretion": (
                "elimination",
                "renal_excretion",
            ),
            "elimination.percent_excreted_unchanged": (
                "elimination",
                "percent_excreted_unchanged",
            ),
            "elimination.route_of_elimination": (
                "elimination",
                "route_of_elimination",
            ),
        }

        for path_key, expected in adme_paths.items():
            with self.subTest(path=path_key):
                adme_domain, endpoint = expected

                item = {
                    "value": "Test value",
                    "unit": "test unit",
                    "source": "DailyMed",
                    "source_priority": 1,
                    "evidence_type": "regulatory_label",
                    "evidence": {
                        "section": "12.3 Pharmacokinetics",
                    },
                }

                structural_path = (
                    "pharmacology",
                    "pharmacokinetics",
                    "evidence",
                    path_key,
                    0,
                )

                result = normalize_evidence_record(
                    item,
                    subject="Test drug",
                    structural_path=structural_path,
                )

                self.assertEqual(
                    result["normalization_status"],
                    "normalized_structured",
                )
                self.assertEqual(result["domain"], "pharmacokinetics")
                self.assertEqual(result["adme_domain"], adme_domain)
                self.assertEqual(result["adme_endpoint"], endpoint)
                self.assertEqual(
                    result["fact_id"],
                    f"adme:{adme_domain}:{endpoint}",
                )
                self.assertEqual(result["source"], "DailyMed")
                self.assertEqual(result["unit"], "test unit")
                self.assertEqual(result["original_unit"], "test unit")
                self.assertEqual(result["original_value"], "Test value")
                self.assertEqual(result["object"], "Test value")
                self.assertEqual(
                    result["structural_path"],
                    list(structural_path),
                )

    def test_unavailable_clearance_is_not_normalized(self):
        item = {
            "value": "There is no information available.",
            "source": "PubChem",
            "source_priority": 2,
            "evidence_type": "curated",
            "evidence": {
                "source_description": "PubChem PUG-View: Pharmacokinetics",
            },
        }

        structural_path = (
            "pharmacology",
            "pharmacokinetics",
            "evidence",
            "elimination.clearance",
            0,
        )

        result = normalize_evidence_record(
            item,
            subject="Test drug",
            structural_path=structural_path,
        )

        self.assertIsNone(result["fact_id"])
        self.assertEqual(
            result["normalization_status"],
            "unavailable_review_required",
        )
        self.assertEqual(result["source"], "PubChem")
        self.assertEqual(
            result["original_value"],
            "There is no information available.",
        )
        self.assertIsNone(result["object"])

    def test_path_aware_list_normalization_preserves_sources(self):
        structural_path = (
            "pharmacology",
            "pharmacokinetics",
            "evidence",
            "absorption.bioavailability",
            0,
        )

        dailymed_record = {
            "value": "95%",
            "unit": "%",
            "source": "DailyMed",
            "source_priority": 1,
            "evidence_type": "regulatory_label",
            "evidence": {
                "section": "12.3 Pharmacokinetics",
            },
        }

        pubchem_record = {
            "value": "88%",
            "unit": "%",
            "source": "PubChem",
            "source_priority": 2,
            "evidence_type": "curated",
            "evidence": {
                "source_description": "PubChem PUG-View: Absorption",
                "references": [
                    {"SourceName": "Synthetic PubChem reference"}
                ],
            },
        }

        records = [
            (dailymed_record, structural_path),
            (pubchem_record, structural_path),
        ]

        results = normalize_evidence_records(
            records,
            subject="Test drug",
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["source"], "DailyMed")
        self.assertEqual(results[1]["source"], "PubChem")

        self.assertEqual(
            results[0]["fact_id"],
            "adme:absorption:bioavailability",
        )
        self.assertEqual(
            results[1]["fact_id"],
            "adme:absorption:bioavailability",
        )

        self.assertEqual(results[0]["original_value"], "95%")
        self.assertEqual(results[1]["original_value"], "88%")
        self.assertEqual(results[0]["object"], "95%")
        self.assertEqual(results[1]["object"], "88%")

        self.assertEqual(
            results[1]["source_reference"]["source_description"],
            "PubChem PUG-View: Absorption",
        )
        self.assertEqual(
            results[1]["original_evidence"],
            pubchem_record["evidence"],
        )

    def test_normalizer_remains_backward_compatible_without_paths(self):
        item = {
            "value": "95%",
            "unit": "%",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {},
        }

        result = normalize_evidence_record(item)

        self.assertEqual(
            result["normalization_status"],
            "unclassified_review_required",
        )
        self.assertIsNone(result["fact_id"])


if __name__ == "__main__":
    unittest.main()
