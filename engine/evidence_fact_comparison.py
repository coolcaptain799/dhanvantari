"""
Conservative adapter from normalized Dhanvantari facts to conflict eligibility.

This module only identifies cross-source pairs eligible for later review. It
does not decide agreement/conflict and never modifies source evidence.
"""
from collections import defaultdict
from copy import deepcopy
import json


COMPARABLE_STATUSES = {"normalized_structured", "normalized_class_level"}
CONTEXT_KEYS = ("population", "route", "formulation", "dose", "time_context", "study_context")


def _clean(value):
    if value is None:
        return None
    value = " ".join(str(value).strip().split())
    return value or None


def _pairing_key(fact):
    if not isinstance(fact, dict):
        return None
    status = fact.get("normalization_status")
    if status not in COMPARABLE_STATUSES:
        return None

    subject = _clean(fact.get("subject"))
    fact_id = _clean(fact.get("fact_id"))
    domain = _clean(fact.get("domain"))
    source = _clean(fact.get("source"))
    if not all((subject, fact_id, domain, source)):
        return None

    interaction_partner = None
    if domain == "drug_drug_interactions" and status == "normalized_structured":
        interaction_partner = (
            _clean(fact.get("interacting_drug"))
            or _clean(fact.get("affected_drug"))
        )
        if not interaction_partner:
            return None

    return (
        subject.casefold(), domain, status, fact_id.casefold(),
        interaction_partner.casefold() if interaction_partner else None,
    )


def _eligibility_record(fact):
    context = fact.get("context")
    if not isinstance(context, dict):
        context = {}
    metadata = {
        "fact_id": fact.get("fact_id"),
        "context": {
            key: deepcopy(context.get(key))
            for key in CONTEXT_KEYS
        },
    }
    # Comparison candidates are qualitative/categorical, not numeric PK values.
    return {
        "value": deepcopy(fact.get("original_value")),
        "unit": "normalized_qualitative_fact",
        "source": fact.get("source"),
        "evidence_type": fact.get("evidence_type") or "unknown",
        "evidence": metadata,
    }


def _duplicate_provenance_key(fact):
    """Identify only exact repeats with an explicit shared source reference.

    Missing provenance is not evidence of duplication. Distinct source records
    remain available in the normalized facts inventory regardless of whether
    a repeat is suppressed from candidate-pair multiplication.
    """
    reference = fact.get("source_reference")
    if not isinstance(reference, dict) or not reference:
        return None
    payload = {
        "fact_id": fact.get("fact_id"),
        "source_reference": reference,
        "original_value": fact.get("original_value"),
        "original_unit": fact.get("original_unit"),
        "evidence_type": fact.get("evidence_type"),
        "context": fact.get("context"),
    }
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    except (TypeError, ValueError):
        return None


def build_fact_comparison_candidates(normalized_facts, eligibility_function):
    if not isinstance(normalized_facts, (list, tuple)):
        normalized_facts = []

    groups = defaultdict(list)
    excluded = {"not_comparable_status": 0, "missing_required_identity": 0}
    duplicate_records_suppressed = 0

    for fact in normalized_facts:
        key = _pairing_key(fact)
        if key is None:
            status = fact.get("normalization_status") if isinstance(fact, dict) else None
            if status not in COMPARABLE_STATUSES:
                excluded["not_comparable_status"] += 1
            else:
                excluded["missing_required_identity"] += 1
            continue
        groups[key].append(fact)

    eligible_pairs, ineligible_pairs = [], []
    candidate_count = 0

    for facts in groups.values():
        by_source = defaultdict(list)
        seen_provenance = defaultdict(set)
        source_labels = {}
        for fact in facts:
            source_label = _clean(fact.get("source"))
            source_key = source_label.casefold()
            source_labels.setdefault(source_key, source_label)
            duplicate_key = _duplicate_provenance_key(fact)
            if duplicate_key is not None and duplicate_key in seen_provenance[source_key]:
                duplicate_records_suppressed += 1
                continue
            if duplicate_key is not None:
                seen_provenance[source_key].add(duplicate_key)
            by_source[source_key].append(fact)

        sources = sorted(by_source)
        for index, source_a in enumerate(sources):
            for source_b in sources[index + 1:]:
                for fact_a in by_source[source_a]:
                    for fact_b in by_source[source_b]:
                        candidate_count += 1
                        try:
                            result = eligibility_function(
                                _eligibility_record(fact_a),
                                _eligibility_record(fact_b),
                            )
                        except Exception:
                            result = None

                        if not isinstance(result, dict) or not isinstance(
                            result.get("eligible"), bool
                        ):
                            result = {
                                "eligible": False,
                                "status": "eligibility_evaluation_failed",
                                "reasons": ["eligibility_evaluation_failed"],
                                "missing_context": [],
                                "interpretation": (
                                    "Comparison eligibility could not be "
                                    "established; retain both source records."
                                ),
                            }

                        pair = {
                            "subject": fact_a.get("subject"),
                            "domain": fact_a.get("domain"),
                            "fact_id": fact_a.get("fact_id"),
                            "source_a": source_labels[source_a],
                            "source_b": source_labels[source_b],
                            "eligibility": result,
                        }
                        (eligible_pairs if result.get("eligible") is True
                         else ineligible_pairs).append(pair)

    return {
        "status": "success",
        "scope": "cross_source_comparison_eligibility_only",
        "normalized_fact_count": len(normalized_facts),
        "candidate_pair_count": candidate_count,
        "eligible_pair_count": len(eligible_pairs),
        "ineligible_pair_count": len(ineligible_pairs),
        "duplicate_records_suppressed_from_pairing": duplicate_records_suppressed,
        "excluded_record_counts": excluded,
        "eligible_pairs": eligible_pairs,
        "ineligible_pairs": ineligible_pairs,
        "automatic_agreement_detection": "not_performed",
        "automatic_conflict_detection": "not_performed",
        "warning": (
            "Eligibility permits a later, domain-specific review only. It is "
            "not agreement, contradiction, clinical truth, or proof of source "
            "independence. Qualitative facts must not be compared numerically. "
            "Duplicate suppression affects candidate pairing only; original "
            "evidence records remain retained."
        ),
    }


__all__ = ["build_fact_comparison_candidates"]
