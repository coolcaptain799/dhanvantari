"""Unified, non-inferential summary for Dhanvantari medicine profiles.

This module reports whether profile domains contain returned data. It does not
interpret missing data as a negative finding or make clinical recommendations.
"""
from __future__ import annotations

from typing import Any


def _present(value: Any) -> bool:
    if value is None or value == "":
        return False
    if isinstance(value, dict):
        return any(_present(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return any(_present(item) for item in value)
    if isinstance(value, str):
        return bool(value.strip()) and value.strip().lower() not in {
            "not_assessed", "not_available", "not_reported", "unknown", "none"
        }
    return True


def _domain(value: Any) -> dict:
    if not isinstance(value, dict):
        value = {}
    populated = [key for key, item in value.items() if _present(item)]
    return {
        "status": "available" if populated else "not_reported",
        "populated_fields": populated,
        "populated_field_count": len(populated),
    }


def build_unified_medicine_profile_summary(record: dict) -> dict:
    """Return a stable domain-coverage summary for an aggregated profile."""
    if not isinstance(record, dict):
        raise TypeError("record must be a dictionary")

    pharmacology = record.get("pharmacology") if isinstance(record.get("pharmacology"), dict) else {}
    safety = record.get("safety") if isinstance(record.get("safety"), dict) else {}
    evidence = record.get("evidence") if isinstance(record.get("evidence"), dict) else {}
    chemistry = record.get("chemistry") if isinstance(record.get("chemistry"), dict) else {}
    clinical = record.get("clinical_information") if isinstance(record.get("clinical_information"), dict) else {}

    domains = {
        "identity": _domain(record.get("identity")),
        "molecular_chemistry": _domain(chemistry),
        "physicochemical": _domain(record.get("physicochemical_properties")),
        "physical_properties": _domain(record.get("physical_properties")),
        "admet": _domain(record.get("admet")),
        "pharmacokinetics": _domain(pharmacology.get("pharmacokinetics")),
        "pharmacodynamics": _domain(pharmacology.get("pharmacodynamics")),
        "clinical_safety": _domain(safety.get("clinical_safety_intelligence")),
        "clinical_dosing": _domain(safety.get("clinical_dosing_intelligence")),
        "interactions": _domain(record.get("interactions")),
        "special_populations": _domain(record.get("special_populations")),
        "evidence_provenance": _domain(evidence),
    }
    sources = evidence.get("sources") if isinstance(evidence.get("sources"), list) else []
    source_status_counts = {}
    for source in sources:
        if not isinstance(source, dict):
            continue
        status = str(source.get("status") or "unknown")
        source_status_counts[status] = source_status_counts.get(status, 0) + 1

    available = sum(1 for item in domains.values() if item["status"] == "available")
    return {
        "schema_version": "1.0",
        "summary_type": "domain_coverage_only",
        "overall_status": "partial" if available else "not_assessed",
        "domain_count": len(domains),
        "available_domain_count": available,
        "not_reported_domain_count": len(domains) - available,
        "domains": domains,
        "source_count": len(sources),
        "source_status_counts": source_status_counts,
        "interpretation_policy": {
            "missing_data_is_not_a_negative_finding": True,
            "coverage_is_not_a_measure_of_clinical_validity": True,
            "no_patient_specific_recommendation_is_generated": True,
        },
    }
