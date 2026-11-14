import unittest
from types import SimpleNamespace

from engine.clinical_ddi_correlator import correlate_clinical_ddi_evidence


def evidence_record():
    return SimpleNamespace(
        evidence={
            "perpetrator_drug": "drug-a",
            "affected_drug": "drug-b",
            "source_query_drug_context": None,
            "interacting_drug": "drug-a",
            "enzyme": "CYP3A4",
            "interaction_type": "inhibitor",
        }
    )


def identity(status="resolved", molecular_status="matched", eligible=True):
    return {
        "status": status,
        "ddi_identity_eligible": eligible,
        "molecular_identity": {"status": molecular_status},
    }


class TestDDIEvidenceIdentityGate(unittest.TestCase):
    def setUp(self):
        self.record = evidence_record()
        self.source = {"individual_interactions": [self.record]}

    def test_matching_structures_allow_evidence_and_mark_verified(self):
        result = correlate_clinical_ddi_evidence(
            "drug-a", "drug-b", self.source,
            perpetrator_identity=identity(),
            affected_identity=identity(),
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["identity_status"], "structurally_matched")
        self.assertTrue(result["structural_identity_verified"])
        self.assertEqual(result["counts"]["source_entries"], 1)

    def test_inconclusive_structure_retains_but_labels_evidence(self):
        result = correlate_clinical_ddi_evidence(
            "drug-a", "drug-b", self.source,
            perpetrator_identity=identity(molecular_status="inconclusive"),
            affected_identity=identity(),
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["identity_status"], "identity_inconclusive")
        self.assertFalse(result["structural_identity_verified"])
        self.assertEqual(result["counts"]["source_entries"], 1)

    def test_structural_mismatch_blocks_trusted_evidence_and_preserves_audit(self):
        result = correlate_clinical_ddi_evidence(
            "drug-a", "drug-b", self.source,
            perpetrator_identity=identity(
                status="identity_conflict", molecular_status="mismatch",
                eligible=False,
            ),
            affected_identity=identity(),
        )
        self.assertEqual(result["status"], "identity_conflict")
        self.assertEqual(result["counts"]["source_entries"], 0)
        self.assertEqual(result["rejected_records"]["source_entries"], 1)
        self.assertEqual(
            result["rejected_evidence"]["source_entries"], self.source
        )

    def test_unresolved_partner_blocks_trusted_evidence(self):
        result = correlate_clinical_ddi_evidence(
            "drug-a", "drug-b", self.source,
            perpetrator_identity=identity(
                status="unresolved", molecular_status="inconclusive",
                eligible=False,
            ),
            affected_identity=identity(),
        )
        self.assertEqual(result["status"], "identity_unresolved")
        self.assertEqual(result["counts"]["source_entries"], 0)
        self.assertEqual(result["rejected_records"]["source_entries"], 1)

    def test_legacy_call_without_identity_arguments_is_unchanged(self):
        result = correlate_clinical_ddi_evidence(
            "drug-a", "drug-b", self.source
        )
        self.assertEqual(result["status"], "success")
        self.assertNotIn("identity_status", result)
        self.assertEqual(result["counts"]["source_entries"], 1)


if __name__ == "__main__":
    unittest.main()
