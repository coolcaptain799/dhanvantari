from copy import deepcopy
import unittest

from engine.evidence_engine import (
    assess_evidence_record_quality,
    build_evidence_report,
)


def _record(evidence_metadata=None, **overrides):
    item = {
        "value": "Cmax 120 ng/mL",
        "unit": "ng/mL",
        "source": "DailyMed",
        "source_priority": 1,
        "evidence_type": "regulatory_label",
        "evidence": evidence_metadata,
    }
    item.update(overrides)
    return {
        "identity": {"generic_name": "example medicine"},
        "pharmacology": {"pharmacokinetics": {"quantitative_parameters": [item]}},
        "evidence": {"sources": [{"source": "DailyMed", "status": "success"}], "conflicts": []},
    }


class TestEvidenceProvenanceQuality(unittest.TestCase):
    def test_record_with_source_reference_is_traceable(self):
        item = _record({"section": "12.3 Pharmacokinetics", "set_id": "spl-123"})[
            "pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        result = assess_evidence_record_quality(item, ("pharmacology", "pharmacokinetics"))
        self.assertEqual(result["status"], "traceable_metadata_present")
        self.assertEqual(result["available_reference_fields"], ["set_id", "section"])
        self.assertFalse(result["scientific_validity_assessed"])

    def test_missing_provenance_is_reported_not_discarded(self):
        item = _record(None)["pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        result = assess_evidence_record_quality(item)
        self.assertEqual(result["status"], "traceability_incomplete")
        self.assertEqual(result["missing_provenance_fields"], ["source_reference_or_evidence_text"])

    def test_missing_core_fields_are_reported(self):
        item = {"value": None, "source": "PubChem", "evidence_type": "curated"}
        result = assess_evidence_record_quality(item)
        self.assertEqual(result["status"], "insufficient_core_metadata")
        self.assertEqual(result["missing_core_fields"], ["value"])

    def test_evidence_report_contains_provenance_quality_summary(self):
        record = _record({"section": "12.3 Pharmacokinetics", "document_id": "doc-1"})
        quality = build_evidence_report(record)["provenance_quality"]
        self.assertEqual(quality["total_records"], 1)
        self.assertEqual(quality["by_status"]["traceable_metadata_present"], 1)
        self.assertEqual(quality["records_with_traceability_gaps"], 0)

    def test_provenance_audit_does_not_mutate_source_evidence(self):
        record = _record({"section": "12.3 Pharmacokinetics", "set_id": "spl-123"})
        before = deepcopy(record)
        build_evidence_report(record)
        self.assertEqual(record, before)


    def test_doi_identifiers_are_normalized_and_reported(self):
        item = _record({"doi": "https://doi.org/10.1000/ABC-123"})[
            "pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        result = assess_evidence_record_quality(item)
        self.assertEqual(result["provenance_identifiers"],
                         [{"type": "doi", "value": "10.1000/abc-123"}])

    def test_shared_document_identifier_is_flagged_without_deduplication(self):
        record = _record({"document_id": "SPL-001", "section": "12.3"})
        item = record["pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        report_input = deepcopy(record)
        report_input["pharmacology"]["pharmacokinetics"]["quantitative_parameters"] = [
            item, {**deepcopy(item), "value": "Cmax 130 ng/mL"}
        ]
        report = build_evidence_report(report_input)["provenance_quality"]
        self.assertEqual(report["duplicate_identifier_group_count"], 1)
        self.assertEqual(report["duplicate_identifier_groups"][0]["identifier_type"], "document_id")
        self.assertEqual(report["duplicate_identifier_groups"][0]["record_count"], 2)
        self.assertEqual(report["total_records"], 2)

    def test_setid_alias_is_normalized_to_set_id(self):
        item = _record({"setid": "ABC-123"})[
            "pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        result = assess_evidence_record_quality(item)
        self.assertEqual(result["provenance_identifiers"],
                         [{"type": "set_id", "value": "abc-123"}])

    def test_plain_source_evidence_text_counts_as_traceability(self):
        item = _record("DailyMed label text, section 12.3")[
            "pharmacology"]["pharmacokinetics"]["quantitative_parameters"][0]
        result = assess_evidence_record_quality(item)
        self.assertEqual(result["status"], "traceable_metadata_present")
        self.assertTrue(result["has_source_evidence_text"])


if __name__ == "__main__":
    unittest.main()
