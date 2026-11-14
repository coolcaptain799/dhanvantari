"""Conservative attribution of retrieved DailyMed evidence to a drug pair.

This module classifies source records; it does not diagnose or score a DDI.
Exact normalized partner-name mentions are required for partner-specific
attribution. CYP mechanism evidence remains mechanistic, not a confirmed
clinical interaction.
"""
import re
import unicodedata


def _norm(value):
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _record_dict(record):
    if isinstance(record, dict):
        return record
    if hasattr(record, "to_dict"):
        try:
            value = record.to_dict()
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}
    return {}


def _contains_exact_name(text, names):
    if not isinstance(text, str) or not text:
        return False
    haystack = unicodedata.normalize("NFKC", text).casefold()
    for name in names:
        if not name:
            continue
        pattern = r"(?<![a-z0-9-])" + r"[\s_]+".join(
            re.escape(part) for part in name.split()
        ) + r"(?![a-z0-9-])"
        if re.search(pattern, haystack):
            return True
    return False


def _partner_names(name, aliases=None):
    values = [name]
    if isinstance(aliases, dict):
        extra = aliases.get(name, [])
        if isinstance(extra, str):
            values.append(extra)
        elif isinstance(extra, (list, tuple, set)):
            values.extend(extra)
    elif isinstance(aliases, (list, tuple, set)):
        values.extend(aliases)
    return sorted({_norm(v) for v in values if _norm(v)}, key=len, reverse=True)


def _evidence_payload(record):
    data = _record_dict(record)
    evidence = data.get("evidence")
    return evidence if isinstance(evidence, dict) else {}


def _classify_record(record, record_type, opposite_names):
    data = _record_dict(record)
    evidence = _evidence_payload(data)
    statement = evidence.get("statement") or data.get("statement") or ""
    interacting_drug = evidence.get("interacting_drug") or data.get("interacting_drug") or data.get("value") or ""
    section = evidence.get("section") or data.get("section") or ""
    text = " ".join(str(x) for x in (statement, interacting_drug, data.get("value", "")) if x)
    exact_partner_match = _norm(interacting_drug) in opposite_names or _contains_exact_name(statement, opposite_names)

    if record_type == "individual_interactions" and exact_partner_match:
        category = "partner_specific_cyp_mechanism"
        interpretation = "A named CYP inhibitor/inducer mechanism is present in this label; this alone does not establish a clinical pairwise DDI."
    elif record_type == "sections" and _contains_exact_name(text, opposite_names):
        category = "partner_named_in_label_section"
        interpretation = "The other medicine is named in label text; the surrounding statement requires clinical interpretation."
    elif record_type == "class_level_interactions":
        category = "class_level_mechanism_or_management"
        interpretation = "Class-level label information; no pair-specific interaction is established."
    elif record_type == "cyp450_interactions":
        category = "general_cyp_pathway_information"
        interpretation = "CYP pathway table information; no pair-specific interaction is established."
    elif record_type == "sections":
        category = "general_ddi_section_context"
        interpretation = "General Drug Interactions section context; no pair-specific interaction is established."
    else:
        category = "non_pair_specific_label_evidence"
        interpretation = "Retrieved label evidence does not explicitly identify the other medicine."

    return {
        "record_type": record_type,
        "category": category,
        "partner_name_match": bool(exact_partner_match or (record_type == "sections" and _contains_exact_name(text, opposite_names))),
        "statement": statement or None,
        "interacting_drug": interacting_drug or None,
        "section": section or None,
        "interpretation_limit": interpretation,
        "source_provenance": {
            "source": data.get("source") or evidence.get("source") or "DailyMed",
            "set_id": evidence.get("set_id"),
            "spl_version": evidence.get("spl_version"),
            "effective_date": evidence.get("effective_date"),
            "document_id": evidence.get("document_id"),
        },
    }


def _classify_pk_record(record, perpetrator_names, affected_names):
    """Attribute a PK result only when both pair members are explicit in its data."""
    data = _record_dict(record)
    evidence = _evidence_payload(data)
    pk_perpetrator = evidence.get("perpetrator_drug")
    pk_affected = evidence.get("affected_drug")
    concomitant = evidence.get("concomitant_drug") or ""

    perpetrator_match = _norm(pk_perpetrator) in perpetrator_names
    affected_match = _norm(pk_affected) in affected_names

    # Some label extractors encode the drug name after a descriptive class prefix,
    # e.g. "Strong CYP2C19 inhibitor: Fluconazole". Require an exact token match.
    concomitant_has_perpetrator = _contains_exact_name(str(concomitant), perpetrator_names)
    concomitant_has_affected = _contains_exact_name(str(concomitant), affected_names)

    # Label PK tables may describe the interacting medicine as the
    # perpetrator and the label's medicine as the affected drug, which can
    # be the reverse of the API request's display order. Pair attribution is
    # therefore direction-neutral, while preserving the source direction.
    reverse_perpetrator_match = _norm(pk_perpetrator) in affected_names
    reverse_affected_match = _norm(pk_affected) in perpetrator_names
    pair_match = (
        (perpetrator_match and affected_match)
        or (reverse_perpetrator_match and reverse_affected_match)
        or (perpetrator_match and concomitant_has_affected)
        or (reverse_affected_match and concomitant_has_perpetrator)
        or (affected_match and concomitant_has_perpetrator)
        or (reverse_perpetrator_match and concomitant_has_affected)
    )

    if pair_match:
        category = "pair_specific_clinical_pk"
        interpretation = (
            "The label's structured PK record explicitly identifies both medicines. "
            "This is pair-specific clinical PK evidence, not by itself a severity score "
            "or a universal patient-level prediction."
        )
    else:
        category = "pk_record_not_pair_attributed"
        interpretation = (
            "The structured PK record does not explicitly identify both members of "
            "the requested pair; retain it as source evidence without pair attribution."
        )

    return {
        "record_type": "clinical_pk_evidence",
        "category": category,
        "partner_name_match": bool(pair_match),
        "queried_label_role": data.get("queried_label_role"),
        "endpoint": evidence.get("endpoint") or evidence.get("outcome_measure"),
        "analyte_scope": evidence.get("analyte_scope"),
        "value": data.get("value", evidence.get("outcome_value")),
        "unit": data.get("unit", evidence.get("outcome_unit")),
        "direction": evidence.get("direction"),
        "confidence_interval": evidence.get("confidence_interval"),
        "perpetrator_drug": pk_perpetrator,
        "affected_drug": pk_affected,
        "concomitant_drug": concomitant or None,
        "source_provenance": {
            "source": data.get("source") or evidence.get("source") or "DailyMed",
            "set_id": evidence.get("setid") or evidence.get("set_id"),
            "source_url": evidence.get("source_url"),
            "effective_date": evidence.get("effective_date"),
        },
        "duplicate_group_id": data.get("duplicate_group_id"),
        "duplicate_record_count": data.get("duplicate_record_count"),
        "interpretation_limit": interpretation,
        "source_record": data,
    }


def attribute_pairwise_dailymed_evidence(
    partner_evidence,
    perpetrator_drug,
    affected_drug,
    aliases=None,
    clinical_pk_evidence=None,
):
    """Classify both partners' DailyMed evidence and explicit pairwise PK records."""
    partner_evidence = partner_evidence if isinstance(partner_evidence, dict) else {}
    roles = {
        "perpetrator": (perpetrator_drug, affected_drug),
        "affected": (affected_drug, perpetrator_drug),
    }
    output = {
        "status": "classified",
        "partners": {},
        "clinical_pk_evidence": {
            "status": "not_available",
            "records_classified": 0,
            "category_counts": {},
            "evidence": [],
        },
        "pairwise_conclusion": "not_established",
        "policy": (
            "A partner-name match or CYP mechanism is not, by itself, confirmation "
            "of a clinical DDI. Explicit pair-specific clinical PK measurements are "
            "reported as evidence, while a pairwise clinical conclusion remains "
            "separate and requires appropriate identity confidence and interpretation."
        ),
    }
    for role, (subject, opposite) in roles.items():
        result = partner_evidence.get(role)
        result = result if isinstance(result, dict) else {}
        opposite_names = _partner_names(opposite, aliases)
        classified = []
        for record_type in ("individual_interactions", "cyp450_interactions", "class_level_interactions", "sections"):
            records = result.get(record_type, [])
            if not isinstance(records, list):
                continue
            for record in records:
                classified.append(_classify_record(record, record_type, opposite_names))
        counts = {}
        for item in classified:
            counts[item["category"]] = counts.get(item["category"], 0) + 1
        output["partners"][role] = {
            "generic_name": subject,
            "status": result.get("status", "not_available"),
            "records_classified": len(classified),
            "category_counts": counts,
            "evidence": classified,
        }

    pk_input = clinical_pk_evidence if isinstance(clinical_pk_evidence, dict) else {}
    pk_records = pk_input.get("records", [])
    pk_classified = []
    if isinstance(pk_records, list):
        perpetrator_names = _partner_names(perpetrator_drug, aliases)
        affected_names = _partner_names(affected_drug, aliases)
        pk_classified = [
            _classify_pk_record(record, perpetrator_names, affected_names)
            for record in pk_records
        ]
    pk_counts = {}
    for item in pk_classified:
        pk_counts[item["category"]] = pk_counts.get(item["category"], 0) + 1
    output["clinical_pk_evidence"] = {
        "status": "classified" if pk_classified else pk_input.get("status", "not_available"),
        "records_classified": len(pk_classified),
        "category_counts": pk_counts,
        "evidence": pk_classified,
        "interpretation_limit": (
            "Pair-specific PK attribution requires explicit structured identification "
            "of both medicines. Classification does not establish severity or a "
            "patient-specific outcome."
        ),
    }
    return output


__all__ = ["attribute_pairwise_dailymed_evidence"]
