"""Transparent evidence-support assessment for pairwise clinical DDI evidence.

This module grades the support and traceability of retrieved evidence. It does
NOT estimate DDI probability, severity, or patient-specific clinical risk.
"""
from __future__ import annotations

import re
from typing import Any


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _items(value: Any) -> list:
    return value if isinstance(value, list) else []


def _evidence(record: Any) -> dict:
    data = _mapping(record)
    nested = _mapping(data.get("evidence"))
    return nested if nested else data


def _source(record: Any) -> str:
    data = _mapping(record)
    evidence = _evidence(data)
    provenance = _mapping(evidence.get("source_provenance"))
    value = provenance.get("source") or data.get("source") or evidence.get("source")
    return str(value).strip() if value else "unknown"


def _provenance_complete(record: Any) -> bool:
    evidence = _evidence(record)
    provenance = _mapping(evidence.get("source_provenance"))
    source = provenance.get("source") or _mapping(record).get("source") or evidence.get("source")
    locator = any(provenance.get(key) for key in (
        "set_id", "spl_set_id", "document_id", "label_id", "source_url", "url"
    ))
    version_or_date = any(provenance.get(key) for key in (
        "version", "spl_version", "effective_date", "effective_time"
    ))
    return bool(source and locator and version_or_date)


def _pair_specific(record: Any) -> bool:
    data = _mapping(record)
    evidence = _evidence(data)
    category = data.get("category") or evidence.get("category") or evidence.get("recommendation_type")
    # A name match only proves that the label mentions the other medicine.
    # It does not make generic label context or a CYP mechanism pair-specific
    # clinical evidence. Promote only explicitly classified pair-level records.
    if category == "pair_specific_clinical_pk":
        return True

    if category in {
        "pair_specific_recommendation",
        "avoid_concomitant_use",
        "dose_adjustment",
        "monitoring",
    }:
        # A management category alone is not enough: require both sides of
        # the interaction to be explicitly named in the source record.
        # Identity matching is handled separately by the identity gate.
        perpetrator = evidence.get("perpetrator_drug") or data.get("perpetrator_drug")
        affected = evidence.get("affected_drug") or data.get("affected_drug")
        return bool(
            isinstance(perpetrator, str) and perpetrator.strip()
            and isinstance(affected, str) and affected.strip()
        )

    return False


def _identity_state(identity: Any) -> str:
    identity = _mapping(identity)
    states = []
    for role in ("perpetrator", "affected"):
        item = _mapping(identity.get(role))
        if not item:
            return "not_assessed"
        molecular = _mapping(item.get("molecular_identity"))
        molecular_status = molecular.get("status")
        if item.get("status") == "identity_conflict" or molecular_status == "mismatch":
            return "conflict"
        if item.get("ddi_identity_eligible") is not True:
            return "ineligible"
        states.append("matched" if molecular_status == "matched" else "inconclusive")
    return "structurally_matched" if all(x == "matched" for x in states) else "identity_inconclusive"


def _collect_records(dailymed: Any, recommendations: Any) -> list:
    records = []
    dailymed = _mapping(dailymed)
    recommendations = _mapping(recommendations)

    pk = _mapping(dailymed.get("clinical_pk_evidence"))
    records.extend(_items(pk.get("records")))
    attribution = _mapping(dailymed.get("evidence_attribution"))
    attributed_pk = _mapping(attribution.get("clinical_pk_evidence"))
    records.extend(_items(attributed_pk.get("evidence")))
    for partner in _mapping(attribution.get("partners")).values():
        records.extend(_items(_mapping(partner).get("evidence")))

    # Keep raw DailyMed partner records visible as evidence records, but do not
    # silently promote them to pair-specific evidence.
    for partner in _mapping(dailymed.get("partner_evidence")).values():
        partner = _mapping(partner)
        for key in ("individual_interactions", "cyp450_interactions",
                    "class_level_interactions", "sections"):
            records.extend(_items(partner.get(key)))

    for key in ("avoid_concomitant_use", "dose_adjustment", "monitoring"):
        records.extend(_items(recommendations.get(key)))
    return records


def _statement(record: Any) -> str:
    data = _mapping(record)
    evidence = _evidence(data)
    return " ".join(str(value) for value in (
        evidence.get("recommendation"),
        evidence.get("original_statement"),
        evidence.get("original_statement"),
        evidence.get("statement"),
        data.get("recommendation"),
        data.get("statement"),
    ) if value)


def _detect_explicit_disagreement(records: list) -> list:
    """Detect only explicit avoid-vs-permit language; do not infer conflict."""
    avoid = re.compile(r"\b(?:avoid|contraindicated|do not use|should not be coadministered)\b", re.I)
    permit = re.compile(
        r"\b(?:may be coadministered|can be coadministered|may be used concomitantly|"
        r"no dose adjustment (?:is )?necessary|does not require dose adjustment)\b", re.I
    )
    avoid_hits, permit_hits = [], []
    for record in records:
        statement = _statement(record)
        if avoid.search(statement):
            avoid_hits.append(record)
        if permit.search(statement):
            permit_hits.append(record)
    if not avoid_hits or not permit_hits:
        return []
    return [{
        "type": "explicit_management_statement_disagreement",
        "avoid_statement_count": len(avoid_hits),
        "permissive_statement_count": len(permit_hits),
        "resolution": "unresolved",
        "interpretation_limit": (
            "Retrieved source statements contain explicit avoid-use and permissive "
            "management language. Context, dose, population, timing and label version "
            "must be reviewed before drawing a clinical conclusion."
        ),
    }]


def assess_clinical_ddi_evidence_support(
    identity_resolution: Any,
    dailymed_evidence: Any = None,
    clinical_recommendations: Any = None,
) -> dict:
    """Return a transparent evidence-support grade, never a clinical risk score."""
    identity_state = _identity_state(identity_resolution)
    records = _collect_records(dailymed_evidence, clinical_recommendations)
    pair_records = [record for record in records if _pair_specific(record)]
    sources = sorted({_source(record) for record in pair_records if _source(record) != "unknown"})
    independent_locators = set()
    for record in pair_records:
        evidence = _evidence(record)
        provenance = _mapping(evidence.get("source_provenance"))
        source = _source(record)
        locator = (
            provenance.get("set_id") or provenance.get("spl_set_id")
            or provenance.get("document_id") or provenance.get("label_id")
            or provenance.get("source_url") or provenance.get("url")
        )
        if locator:
            independent_locators.add((source, str(locator)))

    provenance_count = sum(1 for record in pair_records if _provenance_complete(record))
    disagreements = _detect_explicit_disagreement(pair_records)

    if identity_state in {"conflict", "ineligible", "not_assessed"}:
        grade = "insufficient"
        reason = "Identity eligibility is absent or conflicting; evidence cannot be promoted to a pair-level assessment."
    elif not pair_records:
        grade = "insufficient"
        reason = "No pair-specific clinical evidence was identified in the supplied records."
    elif disagreements:
        grade = "limited"
        reason = "Explicitly discordant management statements require source-level clinical review."
    elif identity_state == "identity_inconclusive":
        grade = "limited"
        reason = "Pair-specific records exist, but molecular identity is not fully confirmed."
    elif provenance_count == 0:
        grade = "limited"
        reason = "Pair-specific records exist, but source traceability is incomplete."
    elif any(
        (_mapping(_evidence(record)).get("category") == "pair_specific_clinical_pk")
        or (_mapping(record).get("category") == "pair_specific_clinical_pk")
        for record in pair_records
    ):
        grade = "strong"
        reason = "Structurally matched identities and traceable pair-specific clinical PK evidence are present."
    else:
        grade = "moderate"
        reason = "Structurally matched identities and traceable pair-specific regulatory recommendations are present."

    return {
        "status": "assessed",
        "evidence_support": grade,
        "identity_status": identity_state,
        "record_counts": {
            "all_retrieved_records": len(records),
            "pair_specific_records": len(pair_records),
            "pair_specific_records_with_complete_provenance": provenance_count,
            "independent_source_locators": len(independent_locators),
        },
        "source_families": sources,
        "source_disagreements": disagreements,
        "rationale": reason,
        "dimensions": {
            "identity": identity_state,
            "pair_specificity": "present" if pair_records else "not_established",
            "provenance": (
                "complete_for_all_pair_records" if pair_records and provenance_count == len(pair_records)
                else "partial_or_missing"
            ),
            "source_diversity": "multiple_source_families" if len(sources) > 1 else (
                "single_source_family" if sources else "not_established"
            ),
        },
        "scope_limit": (
            "Evidence-support grade describes the traceability and directness of retrieved "
            "evidence. It is not a probability of interaction, severity grade, treatment "
            "recommendation, or patient-specific risk estimate. Duplicate records do not "
            "count as independent evidence."
        ),
    }


__all__ = ["assess_clinical_ddi_evidence_support"]
