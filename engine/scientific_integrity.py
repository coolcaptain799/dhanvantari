"""Conservative scientific-integrity audit for Dhanvantari medicine profiles.

This module checks structure, traceability metadata and explicit evidence coverage.
It does not determine scientific truth, clinical applicability or patient safety.
Missing evidence is reported as a gap, never as a negative finding.
"""
from __future__ import annotations

import math
import json
import re
from collections import Counter
from typing import Any, Iterator

SPECIAL_POPULATION_DOMAINS = (
    "pregnancy", "lactation", "pediatric", "geriatric", "renal", "hepatic",
)
PROVENANCE_KEYS = (
    "source_url", "url", "reference", "references", "doi", "pmid", "pmcid",
    "document_id", "label_id", "set_id", "setid", "source_id", "accession",
    "record_id", "section", "source_section", "reference_number",
    "reference_description", "study_id", "assay_id", "version",
    "effective_date", "version_date", "retrieved_at", "retrieval_date",
)
CONTEXT_KEYS = (
    "population", "species", "route", "formulation", "dose",
    "study_context", "study_design", "time_context",
)
EVIDENCE_KEYS = {"source", "evidence_type", "value"}
NUMERIC_TEXT = re.compile(r"(?<![A-Za-z])[-+]?\d+(?:[.,]\d+)?\s*(?:%|(?:mg|mcg|µg|ug|ng|g|mL|ml|L|h|hr|hours?|minutes?|days?|weeks?|µM|uM|nM|mM|mol/L|mmol/L|mg/L|mcg/mL|µg/mL|ug/mL|ng/mL|mg/kg|mL/min|L/h|L/kg)(?![A-Za-z]))", re.I)


def _has_content(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (dict, list, tuple, set)):
        return bool(value)
    if isinstance(value, float):
        return math.isfinite(value)
    return True


def _metadata(record: dict) -> dict:
    value = record.get("evidence")
    if isinstance(value, dict):
        return value
    return {}


def _structured_source_identifiers(record: dict) -> dict:
    """Extract stable identifiers from known structured source payloads.

    ChEMBL records carry assay/document/target identifiers in nested objects,
    while curated mechanism records carry PubMed references in mechanism_refs.
    These are source identifiers, not independent proof that a claim is valid.
    """
    identifiers = {}
    for key in ("activity_chembl_id", "molecule_chembl_id", "target_chembl_id"):
        value = record.get(key)
        if _has_content(value):
            identifiers[key] = value

    for parent_key in ("assay", "document", "target"):
        nested = record.get(parent_key)
        if isinstance(nested, dict):
            chembl_id = nested.get("chembl_id")
            if _has_content(chembl_id):
                identifiers[f"{parent_key}_chembl_id"] = chembl_id

    metadata = _metadata(record)
    mechanism_refs = metadata.get("mechanism_refs")
    if isinstance(mechanism_refs, list):
        refs = []
        for ref in mechanism_refs:
            if not isinstance(ref, dict):
                continue
            item = {
                key: ref[key]
                for key in ("ref_type", "ref_id", "ref_url")
                if _has_content(ref.get(key))
            }
            if item:
                refs.append(item)
        if refs:
            identifiers["mechanism_refs"] = refs
    return identifiers


def _has_provenance(record: dict) -> bool:
    metadata = _metadata(record)
    if any(_has_content(metadata.get(key)) for key in PROVENANCE_KEYS):
        return True
    if any(_has_content(record.get(key)) for key in PROVENANCE_KEYS):
        return True
    if _structured_source_identifiers(record):
        return True
    evidence_text = record.get("evidence")
    return isinstance(evidence_text, str) and bool(evidence_text.strip())


def _iter_evidence_records(value: Any, path: str = "$") -> Iterator[tuple[dict, str]]:
    if isinstance(value, dict):
        if "value" in value and bool({"source", "evidence_type"}.intersection(value)):
            yield value, path
        for key, child in value.items():
            if key == "evidence" and isinstance(child, dict):
                # Provenance metadata is part of its parent claim, not a new claim.
                continue
            yield from _iter_evidence_records(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _iter_evidence_records(child, f"{path}[{index}]")


def _evidence_field_type_issues(record: dict) -> list[str]:
    """Identify malformed core evidence field types without coercing source data."""
    issues = []
    for key in ("source", "evidence_type"):
        value = record.get(key)
        if _has_content(value) and not isinstance(value, str):
            issues.append(f"{key}_must_be_string")
    value = record.get("value")
    if isinstance(value, float) and not math.isfinite(value):
        issues.append("value_must_be_finite_json_value")
    elif _has_content(value):
        try:
            # Reject non-JSON objects rather than silently converting them
            # into strings in audit fingerprints.
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError, OverflowError):
            issues.append("value_must_be_finite_json_value")
    return issues


def _is_numeric_claim(value: Any) -> bool:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return True
    return isinstance(value, str) and bool(NUMERIC_TEXT.search(value))


def _claim_context_gaps(record: dict, path: str) -> list[str]:
    lowered = path.casefold()
    if not any(token in lowered for token in ("pharmacokinetic", "pharmacodynamics", "admet", "absorption", "distribution", "metabolism", "excretion", "clearance", "half_life", "half-life", "tmax", "cmax", "auc")):
        return []
    if not _is_numeric_claim(record.get("value")):
        return []
    metadata = _metadata(record)
    nested = metadata.get("context") if isinstance(metadata.get("context"), dict) else {}
    available = {}
    for key in CONTEXT_KEYS:
        value = record.get(key)
        if not _has_content(value):
            value = metadata.get(key)
        if not _has_content(value):
            value = nested.get(key)
        if _has_content(value):
            available[key] = value
    # Population/species and administration context are the minimum needed
    # to prevent unsupported cross-study comparisons. Missing items are gaps,
    # not a reason to discard the original source observation.
    gaps = []
    if not (available.get("population") or available.get("species")):
        gaps.append("population_or_species")
    if not available.get("route"):
        gaps.append("route")
    if not available.get("formulation"):
        gaps.append("formulation")
    if not (available.get("dose") or available.get("study_context") or available.get("study_design")):
        gaps.append("dose_or_study_context")
    return gaps


def audit_scientific_integrity(profile: Any, source: str = "unknown") -> dict:
    """Return structural, traceability and coverage findings for one profile."""
    fatal = []
    warnings = []
    coverage_gaps = []
    if not isinstance(profile, dict):
        return {
            "source": source,
            "structurally_valid": False,
            "fatal_issues": ["profile_not_object"],
            "warnings": [],
            "coverage_gaps": [],
            "evidence_record_count": 0,
            "traceable_evidence_count": 0,
            "evidence_records": [],
            "scientific_validity_assessed": False,
        }

    if profile.get("schema_version") != "2.0":
        fatal.append("schema_version_not_2.0")

    identity = profile.get("identity")
    if not isinstance(identity, dict):
        fatal.append("identity_missing_or_not_object")
        identity = {}
    name = identity.get("generic_name") or identity.get("product_name") or identity.get("preferred_name")
    if not isinstance(name, str) or not name.strip():
        fatal.append("canonical_identity_name_missing")
    profile_type = profile.get("profile_type")
    if profile_type not in {"active_ingredient", "product"}:
        fatal.append("unsupported_or_missing_profile_type")
    rxnorm_key = "ingredient_rxnorm_id" if profile_type == "active_ingredient" else "product_rxnorm_id"
    rxnorm_id = identity.get(rxnorm_key) or identity.get("rxnorm_id")
    if not _has_content(rxnorm_id):
        warnings.append("rxnorm_identity_identifier_missing")

    admet = profile.get("admet")
    if not isinstance(admet, dict):
        fatal.append("admet_domain_missing_or_not_object")
        admet = {}
    admet_status = admet.get("prediction_status") or admet.get("assessment_status") or "not_assessed"
    if str(admet_status).casefold() in {"not_assessed", "unknown", "not_evaluated", "not_available"}:
        coverage_gaps.append("admet_not_assessed")

    populations = profile.get("special_populations")
    if not isinstance(populations, dict):
        fatal.append("special_populations_domain_missing_or_not_object")
        populations = {}
    for domain in SPECIAL_POPULATION_DOMAINS:
        if domain not in populations or not _has_content(populations.get(domain)):
            coverage_gaps.append(f"special_population_{domain}_not_assessed")
        elif isinstance(populations.get(domain), str) and populations[domain].strip().casefold() in {
            "safe", "no risk", "no_risk", "negative", "none",
        }:
            warnings.append(f"special_population_{domain}_uses_unqualified_negative_assertion")

    evidence_results = []
    duplicate_signatures = []
    for record, path in _iter_evidence_records(profile):
        missing = []
        for key in ("source", "evidence_type", "value"):
            value = record.get(key)
            is_empty = (
                value is None
                or (isinstance(value, str) and not value.strip())
                or (isinstance(value, (dict, list, tuple, set)) and not value)
            )
            if key not in record or is_empty:
                missing.append(key)
        field_type_issues = _evidence_field_type_issues(record)
        provenance_present = _has_provenance(record)
        context_gaps = _claim_context_gaps(record, path)
        status = (
            "insufficient_core_metadata" if missing
            else "invalid_field_types" if field_type_issues
            else "traceability_incomplete" if not provenance_present
            else "context_incomplete" if context_gaps
            else "traceable_metadata_present"
        )

        # Detect exact repeated source claims without collapsing independent
        # observations from different sources or changing the profile itself.
        metadata = _metadata(record)
        provenance = {
            key: metadata.get(key, record.get(key))
            for key in PROVENANCE_KEYS
            if _has_content(metadata.get(key, record.get(key)))
        }
        structured_provenance = _structured_source_identifiers(record)
        if structured_provenance:
            provenance["structured_source_identifiers"] = structured_provenance
        signature = None
        if not missing:
            signature = json.dumps(
                {
                    "source": record.get("source"),
                    "evidence_type": record.get("evidence_type"),
                    "value": record.get("value"),
                    "provenance": provenance,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                default=str,
            )
        duplicate_signatures.append(signature)
        evidence_results.append({
            "path": path,
            "source": record.get("source") if isinstance(record.get("source"), str) else None,
            "evidence_type": record.get("evidence_type") if isinstance(record.get("evidence_type"), str) else None,
            "value_preview": str(record.get("value"))[:180] if _has_content(record.get("value")) else None,
            "status": status,
            "missing_core_fields": missing,
            "invalid_field_types": field_type_issues,
            "provenance_present": provenance_present,
            "numeric_context_gaps": context_gaps,
            "duplicate_count": 1,
            "duplicate_occurrence": False,
            "scientific_validity_assessed": False,
        })

    signature_counts = Counter(
        signature for signature in duplicate_signatures if signature is not None
    )
    duplicate_group_count = sum(count > 1 for count in signature_counts.values())
    duplicate_record_count = sum(
        count for count in signature_counts.values() if count > 1
    )
    signature_paths = {}
    for item, signature in zip(evidence_results, duplicate_signatures):
        if signature is not None:
            signature_paths.setdefault(signature, []).append(item["path"])
    for item, signature in zip(evidence_results, duplicate_signatures):
        if signature is not None and signature_counts[signature] > 1:
            item["duplicate_count"] = signature_counts[signature]
            item["duplicate_occurrence"] = True
            item["duplicate_paths"] = signature_paths[signature]

    counts = Counter(item["status"] for item in evidence_results)
    if counts.get("insufficient_core_metadata"):
        warnings.append("evidence_records_have_missing_core_metadata")
    if counts.get("invalid_field_types"):
        warnings.append("evidence_records_have_invalid_field_types")
    if counts.get("traceability_incomplete"):
        warnings.append("evidence_records_have_incomplete_provenance")
    if counts.get("context_incomplete"):
        warnings.append("numeric_scientific_claims_have_incomplete_context")
    if duplicate_group_count:
        warnings.append("duplicate_evidence_records_detected")

    remediation = []
    if fatal:
        remediation.append({
            "priority": "high",
            "code": "repair_profile_structure",
            "finding_codes": sorted(set(fatal)),
            "action": "Repair the profile schema and required identity/domain structure, then rerun the audit.",
        })
    if counts.get("insufficient_core_metadata"):
        remediation.append({
            "priority": "high",
            "code": "complete_evidence_core_metadata",
            "finding_codes": ["insufficient_core_metadata"],
            "action": "Review each affected claim and populate its source, evidence_type and value with correctly typed information.",
        })
    if counts.get("invalid_field_types"):
        remediation.append({
            "priority": "high",
            "code": "correct_evidence_field_types",
            "finding_codes": ["invalid_field_types"],
            "action": "Correct malformed source/evidence_type/value fields; do not coerce malformed values into scientific claims.",
        })
    if counts.get("traceability_incomplete"):
        remediation.append({
            "priority": "medium",
            "code": "complete_source_provenance",
            "finding_codes": ["traceability_incomplete"],
            "action": "Record a retrievable source identifier or reference for each affected claim; provenance presence is not source authentication.",
        })
    if counts.get("context_incomplete"):
        remediation.append({
            "priority": "medium",
            "code": "complete_scientific_context",
            "finding_codes": ["context_incomplete"],
            "action": "Review the source and record applicable population/species, route, formulation and dose or study context.",
        })
    if coverage_gaps:
        remediation.append({
            "priority": "medium",
            "code": "review_unassessed_domains",
            "finding_codes": sorted(set(coverage_gaps)),
            "action": "Route unassessed ADMET and special-population domains for evidence review; do not interpret gaps as safety or negative findings.",
        })
    if duplicate_group_count:
        remediation.append({
            "priority": "low",
            "code": "review_duplicate_evidence",
            "finding_codes": ["duplicate_evidence_records_detected"],
            "action": "Review repeated records against their source documents and retain distinct observations where scientifically justified.",
        })
    if "rxnorm_identity_identifier_missing" in warnings:
        remediation.append({
            "priority": "medium",
            "code": "review_medicine_identity_mapping",
            "finding_codes": ["rxnorm_identity_identifier_missing"],
            "action": "Review the canonical medicine identity and add a verified RxNorm identifier when an appropriate concept exists.",
        })
    if any(code.endswith("_uses_unqualified_negative_assertion") for code in warnings):
        remediation.append({
            "priority": "high",
            "code": "review_unqualified_negative_assertions",
            "finding_codes": sorted(code for code in warnings if code.endswith("_uses_unqualified_negative_assertion")),
            "action": "Replace unsupported blanket negative wording with source-linked, population- and context-specific evidence or mark the domain unassessed.",
        })

    return {
        "source": source,
        "name": name.strip() if isinstance(name, str) else None,
        "profile_type": profile_type,
        "rxnorm_id": str(rxnorm_id) if _has_content(rxnorm_id) else None,
        "structurally_valid": not fatal,
        "fatal_issues": fatal,
        "warnings": sorted(set(warnings)),
        "coverage_gaps": sorted(set(coverage_gaps)),
        "admet_status": str(admet_status),
        "special_population_status": {
            domain: "assessed_or_populated" if _has_content(populations.get(domain)) else "not_assessed"
            for domain in SPECIAL_POPULATION_DOMAINS
        },
        "evidence_record_count": len(evidence_results),
        "duplicate_evidence_group_count": duplicate_group_count,
        "duplicate_evidence_record_count": duplicate_record_count,
        "traceable_evidence_count": sum(
            item["provenance_present"]
            and not item["missing_core_fields"]
            and not item["invalid_field_types"]
            for item in evidence_results
        ),
        "evidence_status_counts": dict(sorted(counts.items())),
        "evidence_records": evidence_results,
        "remediation": remediation,
        "scientific_validity_assessed": False,
        "interpretation": (
            "Structural and metadata traceability audit only. This report does not "
            "validate scientific truth, clinical applicability, source authenticity, "
            "or clinical safety. Missing evidence is not evidence of absence or safety."
        ),
    }


def audit_profile_collection(profiles: list[tuple[str, Any]]) -> dict:
    """Audit named profiles and summarize catalogue-level quality gaps."""
    results = [audit_scientific_integrity(profile, source) for source, profile in profiles]
    evidence_status_counts = Counter()
    for item in results:
        evidence_status_counts.update(item.get("evidence_status_counts", {}))

    remediation_priority_counts = Counter(
        item["priority"]
        for profile in results
        for item in profile.get("remediation", [])
    )
    evidence_quality_summary = {
        "evidence_record_count": sum(item.get("evidence_record_count", 0) for item in results),
        "status_counts": dict(sorted(evidence_status_counts.items())),
        "traceable_metadata_count": evidence_status_counts.get("traceable_metadata_present", 0),
        "missing_core_metadata_count": evidence_status_counts.get("insufficient_core_metadata", 0),
        "invalid_field_type_count": evidence_status_counts.get("invalid_field_types", 0),
        "incomplete_provenance_count": evidence_status_counts.get("traceability_incomplete", 0),
        "incomplete_scientific_context_count": evidence_status_counts.get("context_incomplete", 0),
        "duplicate_evidence_group_count": sum(
            item.get("duplicate_evidence_group_count", 0) for item in results
        ),
        "duplicate_evidence_record_count": sum(
            item.get("duplicate_evidence_record_count", 0) for item in results
        ),
        "scientific_validity_assessed": False,
    }
    return {
        "audit_type": "scientific_integrity_metadata_audit",
        "profile_count": len(results),
        "structurally_valid_count": sum(item["structurally_valid"] for item in results),
        "structurally_invalid_count": sum(not item["structurally_valid"] for item in results),
        "evidence_quality_summary": evidence_quality_summary,
        "remediation_summary": {
            "profile_count_with_remediation": sum(bool(item.get("remediation")) for item in results),
            "action_count": sum(len(item.get("remediation", [])) for item in results),
            "priority_counts": dict(sorted(remediation_priority_counts.items())),
        },
        "profiles": results,
        "scientific_validity_assessed": False,
        "release_boundary": "medicine_information_and_evidence_traceability_demonstration_only",
    }
