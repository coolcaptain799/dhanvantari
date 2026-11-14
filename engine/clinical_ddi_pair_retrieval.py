"""Pair-level orchestration for conservative DailyMed DDI evidence retrieval.

Retrieves validated label evidence separately for each resolved molecule.
It does not infer a drug-drug interaction from label co-mentions.
"""
from engine.clinical_ddi_retrieval import retrieve_dailymed_ddi_evidence
from engine.clinical_ddi_evidence_attribution import attribute_pairwise_dailymed_evidence
from engine.adme_evidence import evidence_to_dict
from engine.clinical_ddi_interpretation import interpret_pairwise_dailymed_evidence
import hashlib
import re


def retrieve_pair_dailymed_evidence(identity_resolution, perpetrator_drug, affected_drug):
    if not isinstance(identity_resolution, dict):
        return {"status": "identity_unavailable", "partners": {}}

    partners = {
        "perpetrator": (perpetrator_drug, identity_resolution.get("perpetrator")),
        "affected": (affected_drug, identity_resolution.get("affected")),
    }
    output = {"status": "not_queried", "partners": {}}

    for role, (name, identity) in partners.items():
        if not isinstance(identity, dict) or identity.get("ddi_identity_eligible") is not True:
            output["partners"][role] = {
                "status": "blocked_by_identity_gate",
                "generic_name": name,
                "message": "DailyMed retrieval was skipped because this partner did not pass the identity eligibility gate.",
            }
            continue
        try:
            opposite_name = affected_drug if role == "perpetrator" else perpetrator_drug
            evidence = retrieve_dailymed_ddi_evidence(name, pair_partner=opposite_name)
            if not isinstance(evidence, dict):
                evidence = {
                    "status": "invalid_source_result",
                    "source": "DailyMed",
                    "generic_name": name,
                    "message": "DailyMed retrieval returned an invalid result.",
                }
        except Exception as exc:
            evidence = {
                "status": "source_error",
                "source": "DailyMed",
                "generic_name": name,
                "message": str(exc),
            }
        output["partners"][role] = evidence

    statuses = [v.get("status") for v in output["partners"].values()]
    if all(s in {"success", "no_ddi_evidence"} for s in statuses):
        output["status"] = "retrieved_for_review"
    elif any(s == "blocked_by_identity_gate" for s in statuses):
        output["status"] = "partially_blocked_by_identity"
    elif any(s == "success" for s in statuses):
        output["status"] = "partially_retrieved"
    else:
        output["status"] = "retrieval_incomplete"

    # Collect structured PK measurements independently of narrative/CYP evidence.
    pk_records = []
    for role, partner_result in output["partners"].items():
        if isinstance(partner_result, dict):
            records = partner_result.get("clinical_pk_evidence", [])
            if isinstance(records, list):
                for record in records:
                    if isinstance(record, dict):
                        item = dict(record)
                        item["queried_label_role"] = role
                        pk_records.append(item)
    output["clinical_pk_evidence"] = {
        "status": "found" if pk_records else "no_matching_structured_pk_evidence",
        "evidence_count": len(pk_records),
        "records": pk_records,
        "interpretation_limit": (
            "Structured PK ratios are reported measurements from a matching label table; "
            "they do not independently establish clinical severity or a universal patient-level effect."
        ),
    }
    _annotate_pk_duplicate_evidence(output["clinical_pk_evidence"])

    # Classify original evidence objects and structured PK records before JSON conversion.
    output["evidence_attribution"] = attribute_pairwise_dailymed_evidence(
        output["partners"],
        perpetrator_drug,
        affected_drug,
        clinical_pk_evidence=output["clinical_pk_evidence"],
    )

    # Convert evidence records to JSON-safe dictionaries; never stringify ADMEEvidence.
    for partner_result in output["partners"].values():
        if not isinstance(partner_result, dict):
            continue
        for key in ("sections", "cyp450_interactions", "individual_interactions", "class_level_interactions"):
            records = partner_result.get(key)
            if isinstance(records, list):
                partner_result[key] = [
                    evidence_to_dict(record) if evidence_to_dict(record) is not None else record
                    for record in records
                ]
        _annotate_exact_duplicate_evidence(partner_result)

    output["interpretation"] = interpret_pairwise_dailymed_evidence(
        identity_resolution, output["evidence_attribution"], output["status"]
    )
    # Retain the established status field for existing API consumers; the
    # richer, evidence-grounded result is exposed in the new interpretation object.
    output["interpretation_status"] = "pairwise_interpretation_pending"
    output["interpretation_policy"] = (
        "Evidence is grouped by the medicine whose validated DailyMed label was queried. "
        "Explicit pair-specific clinical PK measurements are attributed separately from "
        "class-level mechanisms. Evidence retrieval or attribution does not by itself "
        "establish a pairwise clinical conclusion."
    )
    return output


def _normalized_duplicate_text(value):
    if not isinstance(value, str):
        return ""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())


def _annotate_pk_duplicate_evidence(pk_payload):
    """Group repeated PK measurements across label versions without deleting records."""
    records = pk_payload.get("records", []) if isinstance(pk_payload, dict) else []
    seen = {}
    for record in records if isinstance(records, list) else []:
        if not isinstance(record, dict):
            continue
        evidence = record.get("evidence") if isinstance(record.get("evidence"), dict) else {}
        signature_parts = (
            evidence.get("perpetrator_drug"),
            evidence.get("affected_drug"),
            evidence.get("endpoint") or evidence.get("outcome_measure"),
            evidence.get("analyte_scope"),
            record.get("value", evidence.get("outcome_value")),
            record.get("unit", evidence.get("outcome_unit")),
            evidence.get("direction"),
            evidence.get("concomitant_drug_dosage"),
            evidence.get("affected_drug_dose"),
        )
        signature = " | ".join(
            _normalized_duplicate_text(str(part)) if part is not None else ""
            for part in signature_parts
        )
        if not signature.strip(" |"):
            continue
        group_id = "dailymed-pk-dup-" + hashlib.sha256(signature.encode("utf-8")).hexdigest()[:12]
        seen.setdefault(group_id, []).append(record)
    for group_id, grouped in seen.items():
        if len(grouped) < 2:
            continue
        for record in grouped:
            record["duplicate_group_id"] = group_id
            record["duplicate_record_count"] = len(grouped)
            record["duplicate_handling"] = (
                "source_records_retained; same normalized PK measurement repeated across label versions"
            )


def _annotate_exact_duplicate_evidence(partner_result):
    """Annotate exact repeated label statements without deleting source records."""
    seen = {}
    for record_type in ("individual_interactions", "cyp450_interactions", "class_level_interactions", "sections"):
        records = partner_result.get(record_type, [])
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, dict):
                continue
            evidence = record.get("evidence") if isinstance(record.get("evidence"), dict) else {}
            parts = (
                record.get("value"),
                evidence.get("section"),
                evidence.get("interaction_category"),
                evidence.get("clinical_impact"),
                evidence.get("intervention"),
            )
            normalized = " | ".join(_normalized_duplicate_text(part) for part in parts)
            if not normalized.strip(" |"):
                continue
            group_id = "dailymed-dup-" + hashlib.sha256((record_type + "|" + normalized).encode("utf-8")).hexdigest()[:12]
            seen.setdefault(group_id, []).append(record)
    for group_id, grouped in seen.items():
        if len(grouped) < 2:
            continue
        for record in grouped:
            record["duplicate_group_id"] = group_id
            record["duplicate_statement_count"] = len(grouped)
            record["duplicate_handling"] = "source_records_retained; exact normalized statement repeated across retrieved labels"


__all__ = ["retrieve_pair_dailymed_evidence"]
