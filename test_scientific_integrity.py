import unittest

from engine.scientific_integrity import audit_profile_collection, audit_scientific_integrity


def base_profile():
    return {
        "schema_version": "2.0",
        "profile_type": "active_ingredient",
        "identity": {"generic_name": "example", "ingredient_rxnorm_id": "123"},
        "admet": {"prediction_status": "not_assessed"},
        "special_populations": {
            "pregnancy": None, "lactation": None, "pediatric": None,
            "geriatric": None, "renal": None, "hepatic": None,
        },
    }


class ScientificIntegrityTests(unittest.TestCase):
    def test_missing_admet_and_population_data_remain_coverage_gaps(self):
        result = audit_scientific_integrity(base_profile(), "fixture")
        self.assertTrue(result["structurally_valid"])
        self.assertIn("admet_not_assessed", result["coverage_gaps"])
        self.assertEqual(len(result["coverage_gaps"]), 7)
        self.assertFalse(result["scientific_validity_assessed"])

    def test_evidence_requires_core_fields_and_traceable_reference(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacokinetics": {
                "half_life": [{
                    "value": "2 hours",
                    "source": "DailyMed",
                    "evidence_type": "regulatory_label",
                    "evidence": {"set_id": "abc-123", "section": "Clinical Pharmacology"},
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 1)
        self.assertEqual(result["traceable_evidence_count"], 1)
        self.assertEqual(result["evidence_records"][0]["status"], "context_incomplete")
        self.assertIn("numeric_scientific_claims_have_incomplete_context", result["warnings"])

    def test_numbered_target_names_are_not_misclassified_as_numeric_pk_claims(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "mechanism": [{
                    "value": "COX-1 and COX-2 inhibition",
                    "source": "PubChem",
                    "evidence_type": "database_annotation",
                    "evidence": {"record_id": "CID-123"},
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_records"][0]["numeric_context_gaps"], [])
        self.assertEqual(result["evidence_records"][0]["status"], "traceable_metadata_present")

    def test_numeric_pk_claim_with_context_is_traceable(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacokinetics": {
                "half_life": [{
                    "value": 2,
                    "source": "DailyMed",
                    "evidence_type": "regulatory_label",
                    "route": "oral",
                    "formulation": "tablet",
                    "population": "adult human",
                    "dose": "400 mg",
                    "evidence": {"set_id": "abc-123", "section": "Clinical Pharmacology"},
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_records"][0]["status"], "traceable_metadata_present")
        self.assertEqual(result["evidence_records"][0]["numeric_context_gaps"], [])

    def test_missing_reference_is_reported_not_deleted(self):
        profile = base_profile()
        profile["chemistry"] = {
            "molecular_weight": [{
                "value": 123.4, "source": "PubChem", "evidence_type": "computed_descriptor",
            }]
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 1)
        self.assertEqual(result["evidence_records"][0]["status"], "traceability_incomplete")
        self.assertEqual(result["evidence_records"][0]["missing_core_fields"], [])

    def test_exact_duplicate_evidence_is_reported_without_deleting_claims(self):
        profile = base_profile()
        claim = {
            "value": "2 hours",
            "source": "DailyMed",
            "evidence_type": "regulatory_label",
            "evidence": {"set_id": "abc-123", "section": "Clinical Pharmacology"},
        }
        profile["pharmacology"] = {
            "pharmacokinetics": {
                "half_life": [dict(claim), dict(claim)],
            }
        }

        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 2)
        self.assertEqual(result["duplicate_evidence_group_count"], 1)
        self.assertEqual(result["duplicate_evidence_record_count"], 2)
        self.assertTrue(all(item["duplicate_occurrence"] for item in result["evidence_records"]))
        self.assertIn("duplicate_evidence_records_detected", result["warnings"])

    def test_same_value_from_independent_sources_is_not_a_duplicate(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacokinetics": {
                "half_life": [
                    {
                        "value": "2 hours",
                        "source": "DailyMed",
                        "evidence_type": "regulatory_label",
                        "evidence": {"set_id": "abc-123"},
                    },
                    {
                        "value": "2 hours",
                        "source": "PubChem",
                        "evidence_type": "database_annotation",
                        "evidence": {"record_id": "CID-123"},
                    },
                ]
            }
        }

        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 2)
        self.assertEqual(result["duplicate_evidence_group_count"], 0)
        self.assertEqual(result["duplicate_evidence_record_count"], 0)
        self.assertFalse(any(item["duplicate_occurrence"] for item in result["evidence_records"]))

    def test_malformed_evidence_field_types_are_reported_without_coercion(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "mechanism": [{
                    "value": object(),
                    "source": 123,
                    "evidence_type": ["regulatory_label"],
                    "evidence": {"source_url": "https://example.org/source"},
                }]
            }
        }

        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertEqual(evidence["status"], "invalid_field_types")
        self.assertEqual(
            evidence["invalid_field_types"],
            [
                "source_must_be_string",
                "evidence_type_must_be_string",
                "value_must_be_finite_json_value",
            ],
        )
        self.assertIn("evidence_records_have_invalid_field_types", result["warnings"])
        self.assertEqual(evidence["missing_core_fields"], [])

    def test_invalid_field_types_are_not_counted_as_traceable_evidence(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "mechanism": [{
                    "value": "example mechanism",
                    "source": 123,
                    "evidence_type": "regulatory_label",
                    "evidence": {"source_url": "https://example.org/source"},
                }]
            }
        }

        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 1)
        self.assertEqual(result["traceable_evidence_count"], 0)
        self.assertEqual(result["evidence_records"][0]["status"], "invalid_field_types")
        self.assertTrue(result["evidence_records"][0]["provenance_present"])

    def test_non_finite_numeric_evidence_is_invalid_not_silently_missing(self):
        profile = base_profile()
        profile["chemistry"] = {
            "molecular_weight": [{
                "value": float("nan"),
                "source": "PubChem",
                "evidence_type": "computed_descriptor",
                "evidence": {"record_id": "CID-1983"},
            }]
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertEqual(evidence["status"], "invalid_field_types")
        self.assertIn("value_must_be_finite_json_value", evidence["invalid_field_types"])
        self.assertNotIn("value", evidence["missing_core_fields"])

    def test_valid_numeric_and_text_evidence_types_remain_accepted(self):
        profile = base_profile()
        profile["chemistry"] = {
            "molecular_weight": [{
                "value": 151.16,
                "source": "PubChem",
                "evidence_type": "computed_descriptor",
                "evidence": {"record_id": "CID-1983"},
            }]
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertEqual(evidence["invalid_field_types"], [])
        self.assertEqual(evidence["status"], "traceable_metadata_present")

    def test_invalid_profile_identity_is_structural_failure(self):
        profile = base_profile()
        profile["identity"] = {}
        result = audit_scientific_integrity(profile)
        self.assertFalse(result["structurally_valid"])
        self.assertIn("canonical_identity_name_missing", result["fatal_issues"])

    def test_collection_summary_separates_evidence_quality_statuses_and_duplicates(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "mechanism": [
                    {"value": "missing source", "evidence_type": "study"},
                    {
                        "value": "bad source type",
                        "source": 123,
                        "evidence_type": "study",
                        "evidence": {"source_url": "https://example.org/bad"},
                    },
                    {"value": "no provenance", "source": "Study A", "evidence_type": "study"},
                    {
                        "value": 2,
                        "source": "Study B",
                        "evidence_type": "regulatory_label",
                        "route": "oral",
                        "formulation": "tablet",
                        "population": "adult",
                        "dose": "100 mg",
                        "evidence": {"source_url": "https://example.org/label"},
                    },
                    {
                        "value": 2,
                        "source": "Study B",
                        "evidence_type": "regulatory_label",
                        "route": "oral",
                        "formulation": "tablet",
                        "population": "adult",
                        "dose": "100 mg",
                        "evidence": {"source_url": "https://example.org/label"},
                    },
                ]
            }
        }

        result = audit_profile_collection([("fixture", profile)])
        summary = result["evidence_quality_summary"]
        self.assertEqual(summary["evidence_record_count"], 5)
        self.assertEqual(summary["missing_core_metadata_count"], 1)
        self.assertEqual(summary["invalid_field_type_count"], 1)
        self.assertEqual(summary["incomplete_provenance_count"], 1)
        self.assertEqual(summary["incomplete_scientific_context_count"], 0)
        self.assertEqual(summary["traceable_metadata_count"], 2)
        self.assertEqual(summary["duplicate_evidence_group_count"], 1)
        self.assertEqual(summary["duplicate_evidence_record_count"], 2)
        self.assertFalse(summary["scientific_validity_assessed"])

    def test_collection_summary_does_not_call_profiles_clinically_validated(self):
        result = audit_profile_collection([("example", base_profile())])
        self.assertEqual(result["profile_count"], 1)
        self.assertEqual(result["structurally_valid_count"], 1)
        self.assertFalse(result["scientific_validity_assessed"])
        self.assertEqual(result["release_boundary"], "medicine_information_and_evidence_traceability_demonstration_only")

    def test_profile_remediation_is_actionable_and_derived_from_findings(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacokinetics": {
                "half_life": [{
                    "value": 2,
                    "source": "DailyMed",
                    "evidence_type": "regulatory_label",
                    "evidence": {"set_id": "abc-123"},
                }]
            }
        }
        result = audit_scientific_integrity(profile, "fixture")
        codes = {item["code"] for item in result["remediation"]}
        self.assertIn("complete_scientific_context", codes)
        self.assertIn("review_unassessed_domains", codes)
        self.assertTrue(all(item["priority"] in {"high", "medium", "low"} for item in result["remediation"]))
        self.assertTrue(all(item["action"] for item in result["remediation"]))

    def test_collection_remediation_summary_counts_actions_not_clinical_risk(self):
        profile = base_profile()
        result = audit_profile_collection([("fixture", profile)])
        summary = result["remediation_summary"]
        self.assertEqual(summary["profile_count_with_remediation"], 1)
        self.assertGreater(summary["action_count"], 0)
        self.assertEqual(summary["priority_counts"]["medium"], 1)


    def test_numeric_context_parser_does_not_treat_healthy_as_hours(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "study_summary": [{
                    "value": "A total of 20 patients and 25 healthy controls were enrolled.",
                    "source": "PubChem",
                    "evidence_type": "curated",
                    "evidence": {"pmid": "24501102"},
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertEqual(evidence["numeric_context_gaps"], [])
        self.assertEqual(evidence["status"], "traceable_metadata_present")


    def test_explicitly_unreported_study_context_is_preserved_without_guessing(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "study_observations": [{
                    "value": "Single or repeated administration of 15-60 mg/kg acetaminophen to mice.",
                    "source": "PubMed",
                    "evidence_type": "curated",
                    "evidence": {
                        "pmid": "20720158",
                        "context": {
                            "population": "Mice",
                            "species": "Mouse",
                            "route": "Not reported in the PubMed abstract",
                            "formulation": "Not reported in the PubMed abstract",
                            "dose": "15-60 mg/kg; single or repeated administration",
                            "study_context": "Nassini et al. 2010 in-vivo mouse observations",
                        },
                    },
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertEqual(evidence["numeric_context_gaps"], [])
        self.assertEqual(evidence["status"], "traceable_metadata_present")


    def test_nested_chembl_assay_and_document_ids_count_as_provenance(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "bioactivity": [{
                    "value": "0.81",
                    "source": "ChEMBL",
                    "evidence_type": "experimental",
                    "assay": {"chembl_id": "CHEMBL702885"},
                    "document": {"chembl_id": "CHEMBL1134302"},
                    "target": {"chembl_id": "CHEMBL3253"},
                    "molecule_chembl_id": "CHEMBL112",
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertTrue(evidence["provenance_present"])
        self.assertEqual(evidence["status"], "traceable_metadata_present")
        self.assertEqual(result["traceable_evidence_count"], 1)

    def test_nested_pubmed_mechanism_references_count_as_provenance(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "mechanism_of_action": {
                "target_mechanism_evidence": [{
                    "value": "Cyclooxygenase inhibitor",
                    "source": "ChEMBL",
                    "evidence_type": "curated",
                    "evidence": {
                        "mechanism_refs": [{
                            "ref_id": "12660052",
                            "ref_type": "PubMed",
                            "ref_url": "https://europepmc.org/abstract/MED/12660052",
                        }]
                    },
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertTrue(result["evidence_records"][0]["provenance_present"])
        self.assertEqual(result["traceable_evidence_count"], 1)

    def test_repeated_source_claim_reports_all_projection_paths_without_deleting_records(self):
        profile = base_profile()
        claim = {
            "value": "Cyclooxygenase inhibitor",
            "source": "ChEMBL",
            "evidence_type": "curated",
            "evidence": {
                "mechanism_refs": [{
                    "ref_id": "12660052",
                    "ref_type": "PubMed",
                    "ref_url": "https://pubmed.ncbi.nlm.nih.gov/12660052/",
                }]
            },
        }
        profile["pharmacology"] = {
            "mechanism_of_action": {
                "evidence": [claim],
                "source_results": {"ChEMBL": {"mechanisms": [claim]}},
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["evidence_record_count"], 2)
        self.assertEqual(result["duplicate_evidence_group_count"], 1)
        repeated = [item for item in result["evidence_records"] if item["duplicate_occurrence"]]
        self.assertEqual(len(repeated), 2)
        expected_paths = {
            "$.pharmacology.mechanism_of_action.evidence[0]",
            "$.pharmacology.mechanism_of_action.source_results.ChEMBL.mechanisms[0]",
        }
        self.assertEqual(set(repeated[0]["duplicate_paths"]), expected_paths)
        self.assertEqual(set(repeated[1]["duplicate_paths"]), expected_paths)


    def test_unique_evidence_record_has_no_duplicate_projection_paths(self):
        profile = base_profile()
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "bioactivity": [{
                    "value": "0.81",
                    "source": "ChEMBL",
                    "evidence_type": "experimental",
                    "assay": {"chembl_id": "CHEMBL702885"},
                }]
            }
        }
        result = audit_scientific_integrity(profile)
        evidence = result["evidence_records"][0]
        self.assertFalse(evidence["duplicate_occurrence"])
        self.assertNotIn("duplicate_paths", evidence)


    def test_distinct_nested_chembl_assays_are_not_collapsed_as_duplicates(self):
        profile = base_profile()
        common = {
            "value": "0.81",
            "source": "ChEMBL",
            "evidence_type": "experimental",
            "document": {"chembl_id": "CHEMBL1134302"},
            "target": {"chembl_id": "CHEMBL3253"},
            "molecule_chembl_id": "CHEMBL112",
        }
        profile["pharmacology"] = {
            "pharmacodynamics": {
                "bioactivity": [
                    {**common, "assay": {"chembl_id": "CHEMBL702885"}},
                    {**common, "assay": {"chembl_id": "CHEMBL702886"}},
                ]
            }
        }
        result = audit_scientific_integrity(profile)
        self.assertEqual(result["duplicate_evidence_group_count"], 0)
        self.assertEqual(result["duplicate_evidence_record_count"], 0)


if __name__ == "__main__":
    unittest.main()
