import unittest
from unittest.mock import patch

from database.drug_record import DrugRecord
from engine.clinical_safety_intelligence import build_clinical_safety_intelligence
from engine.aggregator import _populate_fda
from APIs.openfda import extract_label_record
import engine.aggregator as aggregator


class TestClinicalSafetyIntelligence(unittest.TestCase):
    def dailymed(self, sections=None, **metadata):
        return {
            "status": "success",
            "selected_setid": metadata.get("setid", "spl-set-1"),
            "selected_title": metadata.get("title", "Example 10 mg tablet"),
            "label_metadata": {
                "spl_version": metadata.get("version", "3"),
                "effective_date": metadata.get("effective", "20260115"),
            },
            "sections": sections or [],
        }

    def section(self, title, text):
        return {"title": title, "text": text}

    def fda(self, labels=None, status="success"):
        return {"status": status, "labels": labels or []}

    def label(self, **values):
        base = {
            "set_id": "fda-set-1", "id": "fda-label-1", "version": "2",
            "effective_time": "20251220", "application_number": ["NDA123"],
            "generic_name": ["example"], "brand_name": ["ExampleBrand"],
            "manufacturer_name": ["Example Pharma"], "route": ["ORAL"],
            "product_ndc": ["12345-678"], "product_type": ["HUMAN PRESCRIPTION DRUG"],
        }
        base.update(values)
        return base

    def test_empty_inputs_are_not_assessed(self):
        result = build_clinical_safety_intelligence()
        self.assertEqual(result["status"], "not_assessed")
        self.assertEqual(result["record_count"], 0)

    def test_successful_sources_without_safety_sections_are_not_negative_findings(self):
        result = build_clinical_safety_intelligence(self.dailymed([]), self.fda([]))
        self.assertEqual(result["status"], "no_safety_sections_found_in_retrieved_labels")
        self.assertTrue(result["interpretation_policy"]["missing_sections_are_not_negative_safety_findings"])

    def test_daily_med_boxed_warning_is_preserved(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("1 BOXED WARNING", "Serious risk described in the label.")
        ]))
        item = result["records"][0]
        self.assertEqual(item["domain"], "boxed_warning")
        self.assertEqual(item["source"], "DailyMed")
        self.assertEqual(item["text"], "Serious risk described in the label.")

    def test_numbered_heading_normalization(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("5.2 Warnings and Precautions", "Use caution as described.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "warnings_and_precautions")

    def test_contraindications_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("4 CONTRAINDICATIONS", "Do not use in the stated condition.")
        ]))
        self.assertEqual(result["coverage_by_domain"]["contraindications"]["status"], "available")

    def test_adverse_reactions_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("6. ADVERSE REACTIONS", "Reported adverse reactions include ...")
        ]))
        self.assertEqual(result["records"][0]["domain"], "adverse_reactions")

    def test_pregnancy_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.1 Pregnancy", "Pregnancy label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "pregnancy")

    def test_lactation_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.2 Lactation", "Lactation label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "lactation")

    def test_pediatric_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.4 Pediatric Use", "Pediatric label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "pediatric")

    def test_geriatric_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.5 Geriatric Use", "Geriatric label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "geriatric")

    def test_renal_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.6 Renal Impairment", "Renal label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "renal")

    def test_hepatic_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("8.7 Hepatic Impairment", "Hepatic label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "hepatic")

    def test_overdose_domain(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("10 OVERDOSAGE", "Overdose label text.")
        ]))
        self.assertEqual(result["records"][0]["domain"], "overdose")

    def test_dailymed_set_id_is_preserved(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "Contraindication text.")
        ], setid="specific-spl-id"))
        self.assertEqual(result["records"][0]["provenance"]["label_set_id"], "specific-spl-id")

    def test_dailymed_version_is_preserved(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "Contraindication text.")
        ], version="7"))
        self.assertEqual(result["records"][0]["provenance"]["label_version"], "7")

    def test_dailymed_effective_date_is_preserved(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "Contraindication text.")
        ], effective="20260201"))
        self.assertEqual(result["records"][0]["provenance"]["effective_date"], "20260201")

    def test_openfda_boxed_warning_is_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(boxed_warning=["Boxed warning content."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "boxed_warning")
        self.assertEqual(result["records"][0]["source"], "openFDA")

    def test_openfda_contraindications_are_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(contraindications=["Contraindication text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "contraindications")

    def test_openfda_do_not_use_is_kept_distinct_from_formal_contraindications(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(do_not_use=["Do not use text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "do_not_use")
        self.assertEqual(result["records"][0]["section"], "do_not_use")

    def test_openfda_warnings_and_precautions_are_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(warnings_and_precautions=["Warning text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "warnings_and_precautions")

    def test_openfda_adverse_reactions_are_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(adverse_reactions=["Adverse reaction text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "adverse_reactions")

    def test_openfda_pregnancy_and_lactation_fields_are_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(pregnancy=["Pregnancy text."], lactation=["Lactation text."])
        ]))
        self.assertEqual({r["domain"] for r in result["records"]}, {"pregnancy", "lactation"})

    def test_openfda_population_fields_are_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(pediatric_use=["Pediatric text."], geriatric_use=["Geriatric text."])
        ]))
        self.assertEqual({r["domain"] for r in result["records"]}, {"pediatric", "geriatric"})

    def test_openfda_overdosage_is_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(overdosage=["Overdose text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "overdose")

    def test_openfda_set_id_is_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(set_id="stable-set-id", warnings=["Warning text."])
        ]))
        self.assertEqual(result["records"][0]["provenance"]["label_set_id"], "stable-set-id")

    def test_openfda_application_number_is_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(contraindications=["Text."], application_number=["NDA999"])
        ]))
        self.assertEqual(result["records"][0]["provenance"]["application_number"], "NDA999")

    def test_product_scope_is_preserved(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(warnings=["Text."], route=["TOPICAL"], brand_name=["Brand X"])
        ]))
        self.assertEqual(result["records"][0]["scope"]["route"], "TOPICAL")
        self.assertEqual(result["records"][0]["scope"]["brand_name"], "Brand X")

    def test_different_product_labels_remain_separate(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(id="label-1", warnings=["Same wording."]),
            self.label(id="label-2", warnings=["Same wording."]),
        ]))
        self.assertEqual(result["record_count"], 2)

    def test_exact_same_source_label_duplicate_is_deduplicated(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "Same text."),
            self.section("Contraindications", "Same text."),
        ]))
        self.assertEqual(result["record_count"], 1)

    def test_same_text_from_two_sources_is_retained_twice(self):
        text = "Same label wording."
        result = build_clinical_safety_intelligence(
            self.dailymed([self.section("Contraindications", text)]),
            self.fda([self.label(contraindications=[text])]),
        )
        self.assertEqual(result["record_count"], 2)
        self.assertEqual({r["source"] for r in result["records"]}, {"DailyMed", "openFDA"})

    def test_source_status_is_reported(self):
        result = build_clinical_safety_intelligence(self.dailymed([]), self.fda([]))
        self.assertEqual(result["source_status"]["DailyMed"]["retrieval_status"], "success")
        self.assertEqual(result["source_status"]["openFDA"]["retrieval_status"], "success")

    def test_partial_source_failure_is_disclosed(self):
        result = build_clinical_safety_intelligence(
            {"status": "error", "message": "offline"}, self.fda([])
        )
        self.assertEqual(result["source_status"]["DailyMed"]["retrieval_status"], "error")
        self.assertEqual(result["status"], "retrieval_incomplete")
        self.assertEqual(
            result["coverage_by_domain"]["contraindications"]["status"],
            "not_assessed_due_to_partial_retrieval",
        )

    def test_available_records_with_partial_source_failure_are_marked_incomplete(self):
        dailymed = self.dailymed([
            self.section("Contraindications", "Label contraindication text.")
        ])
        openfda = {"status": "error", "message": "provider unavailable"}
        result = build_clinical_safety_intelligence(dailymed, openfda)
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(result["status"], "partially_available_retrieval_incomplete")
        self.assertEqual(
            result["coverage_by_domain"]["boxed_warning"]["status"],
            "not_assessed_due_to_partial_retrieval",
        )
        self.assertEqual(
            result["coverage_by_domain"]["contraindications"]["status"],
            "available",
        )

    def test_both_source_failures_are_retrieval_incomplete(self):
        result = build_clinical_safety_intelligence(
            {"status": "error"}, {"status": "error"}
        )
        self.assertEqual(result["status"], "retrieval_incomplete")

    def test_domain_coverage_does_not_claim_absence_when_all_sources_failed(self):
        result = build_clinical_safety_intelligence(
            {"status": "error"}, {"status": "error"}
        )
        self.assertEqual(
            result["coverage_by_domain"]["contraindications"]["status"],
            "not_assessed_due_to_retrieval_failure",
        )

    def test_non_success_sources_are_not_parsed(self):
        result = build_clinical_safety_intelligence(
            {"status": "error", "sections": [self.section("Contraindications", "Should not parse.")]},
            self.fda([self.label(warnings=["Should not parse."])], status="error"),
        )
        self.assertEqual(result["record_count"], 0)

    def test_unknown_dailymed_sections_are_not_misclassified(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Clinical Studies", "Efficacy text."),
        ]))
        self.assertEqual(result["record_count"], 0)

    def test_empty_text_is_ignored(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "   "),
        ]))
        self.assertEqual(result["record_count"], 0)

    def test_non_string_text_is_ignored(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            {"title": "Contraindications", "text": ["not a string"]},
        ]))
        self.assertEqual(result["record_count"], 0)

    def test_domain_coverage_has_all_expected_topics(self):
        result = build_clinical_safety_intelligence()
        expected = {
            "boxed_warning", "contraindications", "warnings_and_precautions",
            "adverse_reactions", "pregnancy", "lactation", "pediatric",
            "geriatric", "renal", "hepatic", "overdose", "do_not_use",
            "pregnancy_lactation_combined", "special_populations_general",
        }
        self.assertEqual(set(result["coverage_by_domain"]), expected)

    def test_missing_domain_status_is_explicit(self):
        result = build_clinical_safety_intelligence(self.dailymed([]))
        self.assertEqual(result["coverage_by_domain"]["contraindications"]["status"], "not_found_in_retrieved_labels")

    def test_record_count_matches_records(self):
        result = build_clinical_safety_intelligence(self.dailymed([
            self.section("Contraindications", "A."),
            self.section("Boxed Warning", "B."),
        ]))
        self.assertEqual(result["record_count"], len(result["records"]))

    def test_policy_disclaims_patient_specific_risk_inference(self):
        result = build_clinical_safety_intelligence()
        self.assertTrue(result["interpretation_policy"]["no_severity_or_patient_specific_risk_inference"])

    def test_policy_disclaims_independent_confirmation_from_shared_label(self):
        result = build_clinical_safety_intelligence()
        self.assertTrue(result["interpretation_policy"]["same_label_content_across_sources_is_not_independent_confirmation"])

    def test_combined_pregnancy_breastfeeding_field_is_not_misclassified_as_pregnancy_only(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(pregnancy_or_breast_feeding=["Combined section text."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "pregnancy_lactation_combined")

    def test_general_specific_populations_section_is_not_misclassified_as_renal_or_hepatic(self):
        result = build_clinical_safety_intelligence(openfda_result=self.fda([
            self.label(use_in_specific_populations=["Combined population section."])
        ]))
        self.assertEqual(result["records"][0]["domain"], "special_populations_general")

    def test_result_is_json_serializable(self):
        import json
        result = build_clinical_safety_intelligence(
            self.dailymed([self.section("Contraindications", "Text.")]),
            self.fda([self.label(warnings=["Warning."])])
        )
        json.dumps(result)

    def test_aggregate_medicine_attaches_safety_intelligence_to_final_record(self):
        fda_result = self.fda([
            self.label(contraindications=["FDA contraindication."],
                       set_id="FDA-SAFETY-SET")
        ])
        dailymed_result = self.dailymed([
            self.section("Boxed Warning", "DailyMed boxed warning."),
            self.section("8.1 Pregnancy", "DailyMed pregnancy section."),
        ])

        def timed_result(record, source_name, function, *args, **kwargs):
            fixtures = {
                "RxNorm / Identity Resolver": {"status": "success", "type": "ingredient", "name": "example"},
                "PubChem": {"status": "no_evidence"},
                "ChEMBL": {"status": "no_evidence"},
                "RxClass + WHO": ({"status": "no_evidence"}, {"status": "no_evidence"}),
                "openFDA": fda_result,
                "DailyMed": dailymed_result,
            }
            return fixtures[source_name]

        def parallel_results(record, operations):
            fixtures = {
                "PubChem": {"status": "no_evidence"},
                "ChEMBL": {"status": "no_evidence"},
                "openFDA": fda_result,
                "DailyMed": dailymed_result,
                "RxClass": {"status": "no_evidence"},
                "PubChem PUG-View": {"status": "no_evidence", "record": {}},
            }
            return {
                name: fixtures[name]
                for name in operations
                if name in fixtures
            }

        with patch.object(aggregator, "_timed_safe_call", side_effect=timed_result), \
             patch.object(aggregator, "_parallel_safe_calls", side_effect=parallel_results), \
             patch.object(aggregator, "_populate_identity"), \
             patch.object(aggregator, "_populate_pubchem"), \
             patch.object(aggregator, "_populate_pubchem_physicochemical"), \
             patch.object(aggregator, "_assess_chembl_molecular_identity", return_value={"status": "mismatch"}), \
             patch.object(aggregator, "_populate_chembl"), \
             patch.object(aggregator, "attach_logd_observations", return_value={"status": "no_evidence"}), \
             patch.object(aggregator, "_populate_logd_interpretation"), \
             patch.object(aggregator, "build_chembl_pharmacodynamics", return_value={"status": "no_evidence"}), \
             patch.object(aggregator, "_populate_fda"), \
             patch.object(aggregator, "_populate_dailymed"), \
             patch.object(aggregator, "build_moa_record", return_value=({"source_results": {}}, {})):
            result = aggregator.aggregate_medicine("example")

        safety = result.to_dict()["safety"]["clinical_safety_intelligence"]
        self.assertEqual(safety["status"], "available")
        self.assertEqual(safety["record_count"], 3)
        self.assertEqual({item["source"] for item in safety["records"]}, {"DailyMed", "openFDA"})
        self.assertTrue(safety["interpretation_policy"]["missing_sections_are_not_negative_safety_findings"])

    def test_drug_record_contains_additive_safety_contract(self):
        record = DrugRecord().to_dict()
        safety = record["safety"]["clinical_safety_intelligence"]
        self.assertEqual(safety["schema_version"], "1.0")
        self.assertEqual(safety["status"], "not_assessed")
        self.assertEqual(safety["records"], [])

    def test_openfda_api_extractor_exposes_regulatory_safety_sections(self):
        raw = {
            "openfda": {"spl_set_id": ["set-raw"], "generic_name": ["example"]},
            "boxed_warning": ["Boxed."],
            "contraindications": ["Contra."],
            "warnings_and_precautions": ["Warnings."],
            "precautions": ["Precautions."],
            "adverse_reactions": ["Adverse."],
            "pediatric_use": ["Pediatric."],
            "geriatric_use": ["Geriatric."],
            "use_in_specific_populations": ["Population."],
            "overdosage": ["Overdose."],
        }
        extracted = extract_label_record(raw)
        for field in (
            "boxed_warning", "contraindications", "warnings_and_precautions",
            "precautions", "adverse_reactions", "pediatric_use", "geriatric_use",
            "use_in_specific_populations", "overdosage",
        ):
            self.assertEqual(extracted[field], raw[field])

    def test_openfda_mapper_preserves_extended_safety_fields(self):
        record = DrugRecord()
        _populate_fda(record, {"status": "success", "labels": [
            self.label(contraindications=["C"], boxed_warning=["B"],
                       warnings_and_precautions=["W"], adverse_reactions=["A"],
                       pediatric_use=["P"], geriatric_use=["G"])
        ]})
        evidence = record.evidence["openfda_label_records"][0]
        for field in ("contraindications", "boxed_warning", "warnings_and_precautions",
                      "adverse_reactions", "pediatric_use", "geriatric_use"):
            self.assertIn(field, evidence)


if __name__ == "__main__":
    unittest.main()
