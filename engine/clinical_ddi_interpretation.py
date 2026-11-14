"""Conservative pair-level interpretation of attributed DailyMed DDI evidence.

This module reports what the retrieved label evidence supports. It does not
calculate clinical severity, patient-specific risk, or infer a DDI from CYP
mechanism/co-mention alone.
"""
from __future__ import annotations


def _identity_status(identity_resolution):
    if not isinstance(identity_resolution, dict):
        return "identity_not_assessed"
    assessments = []
    for role in ("perpetrator", "affected"):
        item = identity_resolution.get(role)
        if not isinstance(item, dict):
            return "identity_not_fully_assessed"
        molecular = item.get("molecular_identity")
        molecular_status = molecular.get("status") if isinstance(molecular, dict) else None
        if item.get("status") == "identity_conflict" or molecular_status == "mismatch":
            return "identity_conflict"
        if item.get("ddi_identity_eligible") is False:
            return "identity_unresolved"
        assessments.append("structurally_matched" if molecular_status == "matched" else "identity_inconclusive")
    return "structurally_matched" if all(x == "structurally_matched" for x in assessments) else "identity_inconclusive"


def _unique_measurement_count(records):
    """Count measurement groups, using explicit duplicate IDs where available."""
    groups = set()
    ungrouped = 0
    for record in records:
        if not isinstance(record, dict):
            continue
        group_id = record.get("duplicate_group_id")
        if group_id:
            groups.add(str(group_id))
        else:
            # Without a source-provided duplicate key, preserve each record as
            # independent rather than guessing that two measurements duplicate.
            ungrouped += 1
    return len(groups) + ungrouped


def interpret_pairwise_dailymed_evidence(identity_resolution, evidence_attribution, retrieval_status):
    attribution = evidence_attribution if isinstance(evidence_attribution, dict) else {}
    pk = attribution.get("clinical_pk_evidence")
    pk = pk if isinstance(pk, dict) else {}
    records = pk.get("evidence", [])
    records = records if isinstance(records, list) else []
    pair_pk = [r for r in records if isinstance(r, dict) and r.get("category") == "pair_specific_clinical_pk"]
    mechanism_count = sum(
        int((partner or {}).get("category_counts", {}).get("partner_specific_cyp_mechanism", 0))
        for partner in (attribution.get("partners") or {}).values()
        if isinstance(partner, dict)
    )
    identity_status = _identity_status(identity_resolution)
    unique_count = _unique_measurement_count(pair_pk)

    if identity_status in {"identity_conflict", "identity_unresolved"}:
        conclusion = identity_status
        status = "identity_gate_restricted"
    elif pair_pk and identity_status == "structurally_matched":
        conclusion = "pair_specific_pk_effect_documented"
        status = "interpreted_with_limits"
    elif pair_pk:
        conclusion = "pair_specific_pk_evidence_identity_inconclusive"
        status = "interpreted_with_identity_limit"
    elif mechanism_count:
        conclusion = "mechanistic_evidence_only"
        status = "mechanism_only"
    elif retrieval_status in {"retrieved_for_review", "partially_retrieved"}:
        conclusion = "no_pair_specific_evidence_identified"
        status = "reviewable_no_pair_specific_finding"
    else:
        conclusion = "insufficient_retrieval"
        status = "retrieval_incomplete"

    return {
        "status": status,
        "identity_status": identity_status,
        "pairwise_conclusion": conclusion,
        "evidence_summary": {
            "pair_specific_pk_record_count": len(pair_pk),
            "pair_specific_pk_unique_measurement_count": unique_count,
            "pair_specific_pk_duplicate_record_count": max(0, len(pair_pk) - unique_count),
            "perpetrator_cyp_mechanism_record_count": mechanism_count,
        },
        "findings": [
            {
                "type": "pair_specific_clinical_pk",
                "record_count": len(pair_pk),
                "unique_measurement_count": unique_count,
                "interpretation": (
                    "The retrieved DailyMed structured record(s) report pair-specific pharmacokinetic measurements. "
                    "These measurements do not independently establish clinical severity or an individual patient's outcome."
                ),
            }
        ] if pair_pk else [],
        "limitations": [
            "CYP mechanism evidence alone is not confirmation of a clinical drug-drug interaction.",
            "Label co-mention is not treated as proof of an interaction.",
            "No severity score or patient-specific risk prediction is calculated.",
            "No pair-specific finding is not proof that the combination has no interaction.",
        ],
        "source_scope": "DailyMed label evidence retrieved for the two requested medicine identities",
    }


__all__ = ["interpret_pairwise_dailymed_evidence"]
