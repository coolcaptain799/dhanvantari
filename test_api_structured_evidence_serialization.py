"""Regression tests for structured evidence serialization at the API boundary."""
import unittest
from dataclasses import dataclass

from engine.adme_evidence import create_evidence
from webapp.server import _to_json_compatible


class StructuredEvidenceSerializationTests(unittest.TestCase):
    def test_adme_evidence_is_serialized_as_structured_fields(self):
        evidence = create_evidence(
            value="Cmax 10 mg/L",
            unit="mg/L",
            source="DailyMed",
            source_priority=1,
            evidence_type="regulatory_label",
            evidence={"section": "12.3", "set_id": "example"},
        )
        result = _to_json_compatible({"pk": [evidence]})
        self.assertEqual(result["pk"][0]["value"], "Cmax 10 mg/L")
        self.assertEqual(result["pk"][0]["source"], "DailyMed")
        self.assertEqual(result["pk"][0]["evidence"]["section"], "12.3")

    def test_nested_dataclasses_are_recursively_serialized(self):
        @dataclass
        class Wrapper:
            record: object
        evidence = create_evidence("text", None, "DailyMed", 1, "regulatory_label")
        result = _to_json_compatible(Wrapper(record={"items": [evidence]}))
        self.assertEqual(result["record"]["items"][0]["evidence_type"], "regulatory_label")

    def test_unknown_objects_are_rejected_not_stringified(self):
        class Unsupported:
            pass
        with self.assertRaises(TypeError):
            _to_json_compatible({"evidence": Unsupported()})

    def test_non_finite_numbers_are_rejected_with_path(self):
        with self.assertRaisesRegex(ValueError, r"\$\.measurement"):
            _to_json_compatible({"measurement": float("nan")})


if __name__ == "__main__":
    unittest.main()
