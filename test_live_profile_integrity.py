"""Structural integrity regression checks for the bundled live profile sample."""

import json
import math
import unittest
from pathlib import Path


PROFILE_PATH = Path(__file__).resolve().parent / "acetaminophen_live_profile.json"


def _walk(value, path="$", findings=None):
    findings = findings if findings is not None else []
    if isinstance(value, dict):
        for key, child in value.items():
            _walk(child, f"{path}.{key}", findings)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _walk(child, f"{path}[{index}]", findings)
    elif isinstance(value, float) and not math.isfinite(value):
        findings.append((path, "non_finite_number"))
    elif isinstance(value, str) and value.startswith("ADMEEvidence("):
        findings.append((path, "stringified_dataclass"))
    return findings


class LiveProfileIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = PROFILE_PATH.read_bytes()
        # The canonical export is UTF-16 with a BOM; decode explicitly.
        cls.profile = json.loads(raw.decode("utf-16"))

    def test_profile_is_valid_schema_v2_active_ingredient_json(self):
        self.assertEqual(self.profile["schema_version"], "2.0")
        self.assertEqual(self.profile["profile_type"], "active_ingredient")
        self.assertEqual(self.profile["identity"]["generic_name"], "acetaminophen")

    def test_no_stringified_adme_evidence_remains(self):
        findings = _walk(self.profile)
        self.assertEqual(findings, [])

    def test_interaction_evidence_is_structured_with_provenance(self):
        records = self.profile["interactions"]["drug_drug"]
        self.assertTrue(records)
        for record in records:
            self.assertIsInstance(record, dict)
            self.assertIn("value", record)
            self.assertIn("source", record)
            self.assertIn("evidence_type", record)
            self.assertIsInstance(record.get("evidence"), dict)

    def test_unassessed_domains_remain_explicitly_unknown(self):
        # Missing special-population records and unassessed ADMET are coverage
        # gaps; they must not be converted into negative/safe assertions.
        self.assertTrue(all(value is None for value in self.profile["special_populations"].values()))
        self.assertEqual(self.profile["admet"]["prediction_status"], "not_assessed")


if __name__ == "__main__":
    unittest.main()
