"""Mixed evidence availability must preserve usable observations."""
from engine.evidence_fact_normalizer import normalize_evidence_record


def _record(value):
    return {
        "value": value,
        "unit": "%",
        "source": "DailyMed",
        "source_priority": 1,
        "evidence_type": "regulatory_label",
        "evidence": {"section": "12.3 Pharmacokinetics"},
    }


def _path():
    return (
        "pharmacology",
        "pharmacokinetics",
        "evidence",
        "absorption.bioavailability",
        0,
    )


def test_mixed_unavailable_and_usable_values_are_not_marked_unavailable():
    result = normalize_evidence_record(
        _record(["There is no information available.", "95%"]),
        subject="Example medicine",
        structural_path=_path(),
    )

    assert result["normalization_status"] == "normalized_structured"
    assert result["fact_id"] == "adme:absorption:bioavailability"
    assert result["object"] == ["There is no information available.", "95%"]


def test_all_unavailable_values_remain_unavailable():
    result = normalize_evidence_record(
        _record(["Not reported", "There is no information available."]),
        subject="Example medicine",
        structural_path=_path(),
    )

    assert result["normalization_status"] == "unavailable_review_required"
    assert result["fact_id"] is None
    assert result["object"] is None


def test_single_unavailable_value_remains_unavailable():
    result = normalize_evidence_record(
        _record("There is no information available."),
        subject="Example medicine",
        structural_path=_path(),
    )

    assert result["normalization_status"] == "unavailable_review_required"
    assert result["fact_id"] is None
