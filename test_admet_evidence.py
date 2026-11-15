"""Regression tests for evidence-only ADMET integration."""
import unittest

from database.drug_record import DrugRecord
from engine.admet_evidence import populate_admet_evidence
from engine.unified_medicine_profile import build_unified_medicine_profile_summary


class AdmetEvidenceIntegrationTests(unittest.TestCase):
    def test_pk_and_toxicology_evidence_are_mapped_without_prediction(self):
        record = DrugRecord()
        record.pharmacology["pharmacokinetics"]["evidence"] = {
            "bioavailability": [{
                "value": "80%", "source": "DailyMed",
                "evidence_type": "regulatory_label",
                "evidence": {"section": "Clinical Pharmacology"},
            }],
            "metabolizing_enzymes": [{
                "value": "CYP2C9", "source": "DailyMed",
                "evidence_type": "regulatory_label",
                "evidence": {"section": "Clinical Pharmacology"},
            }],
        }
        record.pharmacology["pharmacokinetics"]["metabolism"]["metabolites"] = ["Metabolite A"]
        record.pharmacology["pharmacokinetics"]["excretion"]["route_of_elimination"] = ["Renal"]
        record.physicochemical_properties["permeability"] = [{
            "value": "High", "source": "assay", "evidence_type": "experimental"
        }]
        toxicity = {
            "status": "available",
            "annotations": [{
                "domain": ["carcinogenicity"],
                "text": "A source-reported carcinogenicity annotation.",
                "source": "PubChem PUG-View",
                "evidence_type": "unknown",
                "references": [{"ReferenceNumber": 1}],
            }],
        }

        result = populate_admet_evidence(record, toxicity)

        self.assertGreater(result["mapped_evidence_count"], 0)
        self.assertEqual(record.admet["prediction_status"], "not_assessed")
        self.assertEqual(record.admet["absorption"]["permeability"][0]["value"], "High")
        self.assertEqual(record.admet["metabolism"]["enzymes"][0]["value"], "CYP2C9")
        self.assertEqual(record.admet["metabolism"]["metabolites"], ["Metabolite A"])
        self.assertEqual(record.admet["excretion"]["routes"], ["Renal"])
        self.assertIn("A source-reported carcinogenicity annotation.", record.admet["toxicity"]["carcinogenicity"][0]["text"])
        self.assertEqual(record.admet["toxicity"]["data_status"], "source_evidence_available")

        summary = build_unified_medicine_profile_summary(record.to_dict())
        self.assertEqual(summary["domains"]["admet"]["status"], "available")

    def test_no_source_evidence_does_not_mark_admet_assessed(self):
        record = DrugRecord()
        result = populate_admet_evidence(record, {"status": "no_matching_annotations", "annotations": []})
        self.assertEqual(result["status"], "no_evidence")
        self.assertEqual(record.admet["prediction_status"], "not_assessed")
        self.assertEqual(record.admet["toxicity"]["data_status"], "not_assessed")
        summary = build_unified_medicine_profile_summary(record.to_dict())
        self.assertEqual(summary["domains"]["admet"]["status"], "not_reported")


if __name__ == "__main__":
    unittest.main()
