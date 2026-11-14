"""
Conservative adapter from normalized Dhanvantari facts to conflict eligibility.

This module only identifies cross-source pairs eligible for later review. It
does not decide agreement/conflict and never modifies source evidence.
"""
from collections import defaultdict
from copy import deepcopy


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

    interacting_drug = None
    if domain == "drug_drug_interactions" and status == "normalized_structured":
        interacting_drug = _clean(fact.get("interacting_drug"))
        if not interacting_drug:
            return None

    # Keep structured and class-level facts in separate groups.
    return (
        subject.casefold(), domain, status, fact_id.casefold(),
        interacting_drug.casefold() if interacting_drug else None,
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
    # These normalized records are qualitative/categorical, not numeric PK
    # measurements. A fixed unit token prevents comparing them with numeric
    # values or with a different evidence representation.
    return {
        "value": deepcopy(fact.get("original_value")),
        "unit": "normalized_qualitative_fact",
        "source": fact.get("source"),
        "evidence_type": fact.get("evidence_type") or "unknown",
        "evidence": metadata,
    }


def build_fact_comparison_candidates(normalized_facts, eligibility_function):
    if not isinstance(normalized_facts, (list, tuple)):
        normalized_facts = []

    groups = defaultdict(list)
    excluded = {"not_comparable_status": 0, "missing_required_identity": 0}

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
        for fact in facts:
            by_source[_clean(fact.get("source"))].append(fact)

        sources = sorted(by_source)
        for index, source_a in enumerate(sources):
            for source_b in sources[index + 1:]:
                for fact_a in by_source[source_a]:
                    for fact_b in by_source[source_b]:
                        candidate_count += 1
                        result = eligibility_function(
                            _eligibility_record(fact_a),
                            _eligibility_record(fact_b),
                        )
                        pair = {
                            "subject": fact_a.get("subject"),
                            "domain": fact_a.get("domain"),
                            "fact_id": fact_a.get("fact_id"),
                            "source_a": source_a,
                            "source_b": source_b,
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
        "excluded_record_counts": excluded,
        "eligible_pairs": eligible_pairs,
        "ineligible_pairs": ineligible_pairs,
        "automatic_agreement_detection": "not_performed",
        "automatic_conflict_detection": "not_performed",
        "warning": (
            "Eligibility permits a later, domain-specific review only. It is "
            "not agreement, contradiction, clinical truth, or proof of source "
            "independence. Qualitative facts must not be compared numerically."
        ),
    }


__all__ = ["build_fact_comparison_candidates"]
