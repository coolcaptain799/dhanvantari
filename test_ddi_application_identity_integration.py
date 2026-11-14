import unittest
from types import SimpleNamespace
from unittest.mock import patch

from engine.clinical_ddi_correlator import (
    correlate_clinical_ddi_evidence,
    resolve_and_correlate_clinical_ddi_evidence,
)


def record():
    return SimpleNamespace(evidence={
        "perpetrator_drug": "drug-a", "affected_drug": "drug-b",
        "source_query_drug_context": None, "interacting_drug": "drug-a",
        "enzyme": "CYP3A4", "interaction_type": "inhibitor",
    })


def identity(status="resolved", molecular_status="matched", eligible=True):
    return {
        "status": status, "resolved_by": "RxNorm",
        "ddi_identity_eligible": eligible,
        "molecular_identity": {"status": molecular_status},
    }


class TestDDIApplicationIdentityIntegration(unittest.TestCase):
    def setUp(self):
        self.source = {"individual_interactions": [record()]}

    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_entrypoint_resolves_both_partners_and_passes_assessments(self, resolver):
        resolver.side_effect = [identity(), identity()]
        result = resolve_and_correlate_clinical_ddi_evidence("drug-a", "drug-b", self.source)
        self.assertEqual(resolver.call_count, 2)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["identity_status"], "structurally_matched")
        self.assertTrue(result["structural_identity_verified"])
        self.assertEqual(result["counts"]["source_entries"], 1)
        self.assertIn("identity_resolution", result)

    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_structural_conflict_blocks_profile_and_keeps_audit_evidence(self, resolver):
        resolver.side_effect = [identity("identity_conflict", "mismatch", False), identity()]
        result = resolve_and_correlate_clinical_ddi_evidence("drug-a", "drug-b", self.source)
        self.assertEqual(result["status"], "identity_conflict")
        self.assertEqual(result["total_evidence"], 0)
        self.assertEqual(result["rejected_evidence"]["source_entries"], self.source)

    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_inconclusive_structure_is_retained_but_not_verified(self, resolver):
        resolver.side_effect = [identity(molecular_status="inconclusive"), identity()]
        result = resolve_and_correlate_clinical_ddi_evidence("drug-a", "drug-b", self.source)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["identity_status"], "identity_inconclusive")
        self.assertFalse(result["structural_identity_verified"])
        self.assertEqual(result["counts"]["source_entries"], 1)

    @patch("engine.ddi_identity.resolve_ddi_identity")
    def test_resolver_exception_fails_closed(self, resolver):
        resolver.side_effect = [RuntimeError("resolver unavailable"), identity()]
        result = resolve_and_correlate_clinical_ddi_evidence("drug-a", "drug-b", self.source)
        self.assertEqual(result["status"], "identity_unresolved")
        self.assertEqual(result["total_evidence"], 0)
        self.assertEqual(result["rejected_records"]["source_entries"], 1)

    def test_legacy_correlator_interface_remains_compatible(self):
        result = correlate_clinical_ddi_evidence("drug-a", "drug-b", self.source)
        self.assertEqual(result["status"], "success")
        self.assertNotIn("identity_status", result)


if __name__ == "__main__":
    unittest.main()
