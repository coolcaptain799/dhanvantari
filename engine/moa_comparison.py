"""
Mechanism of Action evidence comparison.

Compares explicit source narrative statements with structured ChEMBL
target/action records. A direct concordance requires both target and action
overlap. A missing match is not a contradiction.

The module preserves source evidence and reports comparison traceability.
It does not infer mechanisms, clinical truth, or a primary source.
"""
import re

DIRECT_CONCORDANCE = "direct_concordance"
NO_DIRECT_MATCH = "no_direct_match"


def _normalize_text(value):
    if value is None:
        return ""
    text = str(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _action_terms(action_type):
    normalized = _normalize_text(action_type)
    if normalized in {"inhibitor", "blocker"}:
        return {
            "inhibit", "inhibits", "inhibition", "inhibitor",
            "block", "blocks", "blocking", "blocker",
        }
    if normalized == "activator":
        return {"activate", "activates", "activation", "activator"}
    return set()


def _target_terms(target):
    if not isinstance(target, dict):
        return set()
    normalized = _normalize_text(target.get("preferred_name"))
    return set(normalized.split()) if normalized else set()


def _has_target_match(evidence_text, target):
    target_terms = _target_terms(target)
    if not target_terms:
        return False
    text_terms = set(_normalize_text(evidence_text).split())
    if target_terms.issubset(text_terms):
        return True

    # Permit a narrow explicit gene/protein-symbol alias when ChEMBL's
    # preferred name contains a capitalized symbol, e.g. JAK1 in
    # "Tyrosine-protein kinase JAK1". Avoid arbitrary partial-word matching.
    original_name = target.get("preferred_name") if isinstance(target, dict) else None
    symbols = re.findall(r"\b[A-Z][A-Z0-9-]{1,}\b", str(original_name or ""))
    normalized_symbols = {_normalize_text(symbol) for symbol in symbols}
    if normalized_symbols.intersection(text_terms):
        return True

    target_text = _normalize_text(
        target.get("preferred_name") if isinstance(target, dict) else None
    )
    # Retained existing explicit calcium-channel terminology accommodation.
    if (
        "calcium channel" in target_text
        and "calcium" in text_terms
        and "channel" in text_terms
    ):
        return True
    return False


def _has_action_match(evidence_text, action_type):
    terms = _action_terms(action_type)
    if not terms:
        return False
    text_terms = set(_normalize_text(evidence_text).split())
    return bool(terms.intersection(text_terms))


def _compare_evidence_details(evidence_text, chembl_mechanism):
    target = (
        chembl_mechanism.get("target")
        if isinstance(chembl_mechanism, dict) else None
    )
    action_type = (
        chembl_mechanism.get("action_type")
        if isinstance(chembl_mechanism, dict) else None
    )
    target_match = bool(evidence_text) and _has_target_match(evidence_text, target)
    action_match = bool(evidence_text) and _has_action_match(evidence_text, action_type)

    if target_match and action_match:
        comparison = DIRECT_CONCORDANCE
    else:
        comparison = NO_DIRECT_MATCH

    reasons = []
    if not evidence_text:
        reasons.append("missing_source_statement")
    if not target_match:
        reasons.append("explicit_target_overlap_not_found")
    if not action_match:
        reasons.append("explicit_action_overlap_not_found")

    target = target if isinstance(target, dict) else {}
    return {
        "comparison": comparison,
        "target_match": target_match,
        "action_match": action_match,
        "reasons": reasons,
        "chembl_target_id": target.get("target_chembl_id"),
        "chembl_target_name": target.get("preferred_name"),
        "chembl_action_type": action_type,
    }


def _compare_evidence_to_chembl(evidence_text, chembl_mechanism):
    return _compare_evidence_details(evidence_text, chembl_mechanism)["comparison"]


def _evidence_value(evidence):
    if evidence is None:
        return None
    if isinstance(evidence, dict):
        return evidence.get("value")
    return getattr(evidence, "value", None)


def _compare_pubchem_to_chembl(pubchem_evidence, chembl_mechanism):
    return _compare_evidence_to_chembl(
        _evidence_value(pubchem_evidence), chembl_mechanism
    )


def _compare_dailymed_to_chembl(dailymed_evidence, chembl_mechanism):
    return _compare_evidence_to_chembl(
        _evidence_value(dailymed_evidence), chembl_mechanism
    )


def _source_comparisons(source_name, source_records, chembl_mechanisms):
    comparisons = []
    for source_index, source_record in enumerate(source_records, start=1):
        source_text = _evidence_value(source_record)
        for chembl_index, chembl_mechanism in enumerate(chembl_mechanisms, start=1):
            details = _compare_evidence_details(source_text, chembl_mechanism)
            comparisons.append({
                "source": source_name,
                "source_index": source_index,
                "source_evidence_value": source_text,
                "comparison_source": "ChEMBL",
                "comparison_index": chembl_index,
                **details,
                "interpretation": (
                    "Explicit target and action overlap found; this is "
                    "concordance of the compared statements, not independent "
                    "clinical validation."
                    if details["comparison"] == DIRECT_CONCORDANCE else
                    "No direct target/action match established. This is not "
                    "evidence of contradiction."
                ),
            })
    return comparisons


def compare_moa_evidence(pubchem=None, chembl=None, dailymed=None):
    """
    Compare PubChem and DailyMed MoA statements independently against ChEMBL.

    Returns source-indexed comparison records with target/action traceability.
    No direct match is never promoted to a contradiction.
    """
    result = {
        "status": "no_comparable_evidence",
        "comparison_count": 0,
        "comparisons": [],
        "interpretation_policy": {
            "direct_concordance_requires": ["explicit_target_overlap", "explicit_action_overlap"],
            "no_direct_match_means": "insufficient_overlap_not_contradiction",
            "automatic_contradiction_detection": "not_performed",
            "clinical_truth_assessment": "not_performed",
        },
    }

    if not isinstance(chembl, dict):
        return result
    chembl_mechanisms = chembl.get("mechanisms", [])
    if not isinstance(chembl_mechanisms, list) or not chembl_mechanisms:
        return result

    comparisons = []
    if isinstance(pubchem, dict):
        records = pubchem.get("mechanisms", [])
        if isinstance(records, list):
            comparisons.extend(_source_comparisons("PubChem", records, chembl_mechanisms))
    if isinstance(dailymed, dict):
        records = dailymed.get("mechanisms", [])
        if isinstance(records, list):
            comparisons.extend(_source_comparisons("DailyMed", records, chembl_mechanisms))

    if comparisons:
        result["status"] = "success"
        result["comparison_count"] = len(comparisons)
        result["comparisons"] = comparisons
    return result


__all__ = [
    "DIRECT_CONCORDANCE",
    "NO_DIRECT_MATCH",
    "compare_moa_evidence",
]
