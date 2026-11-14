"""Focused tests for Dhanvantari's central evidence inventory."""

from dataclasses import dataclass
from engine.evidence_engine import (
    build_evidence_report,
    collect_evidence_records,
    classify_evidence_domains,
)


@dataclass
class Evidence:
    value: object
    unit: str | None
    source: str
    source_priority: int
    evidence_type: str
    evidence: dict | None = None


def make_record():
    shared = Evidence(
        value="JAK1 inhibitor",
        unit=None,
        source="DailyMed",
        source_priority=2,
        evidence_type="regulatory_label",
        evidence={"section": "12.1", "field": "mechanism_of_action"},
    )
    return {
        "pharmacology": {
            "mechanism_of_action": {"evidence": [shared]},
            "pharmacokinetics": {
                "absorption": {"evidence": [
                    Evidence(88, "%", "PubChem", 2, "curated",
                             {"field": "bioavailability"})
                ]}
            },
        },
        "interactions": {"drug_drug": [shared]},
        "evidence": {
            "sources": [
                {"source": "DailyMed", "status": "success"},
                {"source": "PubChem", "status": "success"},
                {"source": "ChEMBL", "status": "error"},
            ],
            "conflicts": [],
        },
    }


def test_collect_deduplicates_same_object():
    record = make_record()
    collected = collect_evidence_records(record)
    assert len(collected) == 2


def test_api_success_is_not_evidence_count():
    report = build_evidence_report(make_record())
    assert report["source_retrieval"]["successful_source_count"] == 2
    assert report["evidence"]["total_records"] == 2


def test_confidence_is_not_inferred_from_source_count():
    report = build_evidence_report(make_record())
    assert report["confidence"]["score"] is None
    assert report["confidence"]["label"] == "not_assigned"


def test_missing_independence_metadata_is_not_assumed():
    report = build_evidence_report(make_record())
    assert report["independence"]["status"] == "not_assessed"


def test_domain_classification_from_record_path():
    record = make_record()
    report = build_evidence_report(record)
    domains = report["evidence"]["by_domain"]
    assert domains.get("mechanism_of_action", 0) >= 1
    assert domains.get("pharmacokinetics", 0) >= 1


def test_domain_classification_from_dailymed_section():
    evidence = Evidence(
        value="Avoid concomitant use",
        unit=None,
        source="DailyMed",
        source_priority=2,
        evidence_type="regulatory_label",
        evidence={"section": "7 DRUG INTERACTIONS"},
    )
    assert "drug_drug_interactions" in classify_evidence_domains(
        evidence, ("interactions", "drug_drug", 0)
    )


def test_unknown_domain_is_not_guessed():
    evidence = Evidence(
        value="Unclassified statement",
        unit=None,
        source="DailyMed",
        source_priority=2,
        evidence_type="regulatory_label",
        evidence={"section": "Other information"},
    )
    assert classify_evidence_domains(evidence, ()) == []


if __name__ == "__main__":
    tests = [
        test_collect_deduplicates_same_object,
        test_api_success_is_not_evidence_count,
        test_confidence_is_not_inferred_from_source_count,
        test_missing_independence_metadata_is_not_assumed,
        test_domain_classification_from_record_path,
        test_domain_classification_from_dailymed_section,
        test_unknown_domain_is_not_guessed,
    ]
    for test_case in tests:
        test_case()
    print(f"PASS: {len(tests)}/{len(tests)} Evidence Engine tests")
