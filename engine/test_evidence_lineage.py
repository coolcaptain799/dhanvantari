import unittest

from engine.evidence_engine import (
    classify_source_lineage,
    build_evidence_report,
)


class TestEvidenceSourceLineage(unittest.TestCase):
    def test_dailymed_and_openfda_have_regulatory_lineage(self):
        daily = classify_source_lineage("DailyMed")
        fda = classify_source_lineage("openFDA")
        self.assertEqual(daily["lineage_category"], "regulatory_label")
        self.assertEqual(fda["lineage_category"], "regulatory_data")
        self.assertEqual(daily["independence_status"], "not_established")
        self.assertEqual(fda["independence_status"], "not_established")

    def test_unknown_source_is_not_guessed(self):
        result = classify_source_lineage("Imaginary Clinical API")
        self.assertEqual(result["lineage_category"], "unknown_lineage")
        self.assertEqual(result["provider_lineage"], "unknown")

    def test_report_flags_potential_dailymed_openfda_overlap(self):
        record = {
            "evidence": {
                "sources": [
                    {"source": "DailyMed", "status": "success"},
                    {"source": "openFDA", "status": "success"},
                ],
                "conflicts": [],
            }
        }
        report = build_evidence_report(record)
        relationships = report["source_lineage"]["potential_relationships"]
        self.assertEqual(len(relationships), 1)
        self.assertEqual(
            relationships[0]["relationship"],
            "potential_shared_regulatory_label_content",
        )
        self.assertEqual(report["independence"]["status"], "not_assessed")

    def test_lineage_does_not_change_evidence_inventory_or_domains(self):
        record = {
            "evidence": {
                "sources": [{"source": "PubChem", "status": "success"}],
                "conflicts": [],
            },
            "pharmacology": {
                "mechanism_of_action": {
                    "evidence": [{
                        "source": "PubChem",
                        "evidence_type": "curated",
                        "value": "Example mechanism",
                    }]
                }
            },
        }
        report = build_evidence_report(record)
        self.assertEqual(report["evidence"]["total_records"], 1)
        self.assertEqual(report["evidence"]["classified_record_count"], 1)
        self.assertEqual(report["evidence"]["by_domain"]["mechanism_of_action"], 1)
        self.assertEqual(report["independence"]["status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
