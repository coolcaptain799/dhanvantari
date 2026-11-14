"""
ADME evidence resolver.

Selects the best valid evidence for each ADME field while
retaining all source evidence for traceability.

Selection process:
1. Field-specific source suitability
2. Context compatibility
3. Context specificity when source priority is tied
4. Deterministic fallback when still tied
"""

import re

from engine.adme_source_policy import get_field_source_priority
from engine.adme_evidence import ADMEEvidence
from engine.adme_evidence_quality import score_evidence_context


def is_valid_evidence(evidence):
    """
    Determine whether an evidence object contains a usable value.
    """
    if evidence is None:
        return False

    if not isinstance(evidence, ADMEEvidence):
        return False

    if evidence.value is None:
        return False

    if isinstance(evidence.value, list) and not evidence.value:
        return False

    if evidence.value == "":
        return False

    return True


def _classify_context_compatibility(
    value,
    field_name=None,
):
    """
    Classify whether explicit evidence context is compatible
    with the general ADME field context.

    The classifier is intentionally conservative.

    States:
        compatible
        related
        unknown
        incompatible

    Important:
    - Missing context is NOT treated as incompatible.
    - Animal-specific evidence is incompatible with human/general
      drug half-life selection when the animal species is explicit.
    - Related chemical entities such as salicylate are retained as
      related evidence rather than being discarded.
    """

    text = str(value).lower()

    if field_name != "elimination.half_life":
        return "unknown"

    animal_patterns = (
        "cat",
        "cats",
        "feline",
        "felines",
        "dog",
        "dogs",
        "canine",
        "canines",
        "rat",
        "rats",
        "mouse",
        "mice",
        "rabbit",
        "rabbits",
        "monkey",
        "monkeys",
        "primate",
        "primates",
    )

    for species in animal_patterns:
        # Match complete species terms only. Substring matching can
        # misclassify ordinary words (for example, "cat" in "indicated").
        if re.search(rf"\b{re.escape(species)}\b", text):
            return "incompatible"

    related_entity_patterns = (
        "salicylate",
        "salicylic acid",
        "metabolite",
        "metabolites",
        "conjugate",
        "conjugates",
    )

    for entity in related_entity_patterns:
        if entity in text:
            return "related"

    human_patterns = (
        "human",
        "humans",
        "people",
        "adult patient",
        "adult patients",
        "patient",
        "patients",
    )

    for population in human_patterns:
        if population in text:
            return "compatible"

    drug_entity_patterns = (
        "aspirin",
        "acetylsalicylic acid",
        "asa",
    )

    for entity in drug_entity_patterns:
        if entity in text:
            return "compatible"

    return "unknown"


def _rank_evidence(candidate, field_name=None):
    """
    Generate deterministic ranking information for one evidence object.

    Ranking order:
    1. Field-specific source priority
    2. Context compatibility
    3. Context specificity
    4. Deterministic source name

    Lower source priority is better.

    Context compatibility is evaluated before specificity so that
    highly specific but incompatible evidence cannot outrank
    compatible evidence.
    """

    field_priority = get_field_source_priority(
        field_name,
        candidate.source,
    )

    if field_priority is None:
        field_priority = 999

    context = score_evidence_context(candidate.value)

    compatibility = _classify_context_compatibility(
        candidate.value,
        field_name=field_name,
    )

    compatibility_rank = {
        "compatible": 0,
        "unknown": 1,
        "related": 2,
        "incompatible": 3,
    }.get(
        compatibility,
        1,
    )

    return {
        "candidate": candidate,
        "field_priority": field_priority,
        "context_score": context["score"],
        "context_signals": context["signals"],
        "context_compatibility": compatibility,
        "compatibility_rank": compatibility_rank,
    }


def resolve_field(candidates, field_name=None):
    valid_candidates = [
        candidate
        for candidate in candidates
        if is_valid_evidence(candidate)
    ]

    if not valid_candidates:
        return {
            "primary": None,
            "supporting": []
        }

    ranked = [
        _rank_evidence(
            candidate,
            field_name=field_name,
        )
        for candidate in valid_candidates
    ]

    ranked.sort(
        key=lambda item: (
            item["field_priority"],
            item["compatibility_rank"],
            -item["context_score"],
            item["candidate"].source,
        )
    )

    primary = ranked[0]["candidate"]

    supporting = [
        item["candidate"]
        for item in ranked[1:]
    ]

    return {
        "primary": primary,
        "supporting": supporting,
    }


def normalize_field(candidates, field_name=None):
    """
    Return a normalized representation of one ADME field.
    """

    result = resolve_field(
        candidates,
        field_name=field_name,
    )

    primary = result["primary"]

    return {
        "value": primary.value if primary else None,
        "unit": primary.unit if primary else None,
        "source": primary.source if primary else None,
        "source_priority": (
            primary.source_priority
            if primary
            else None
        ),
        "evidence_type": (
            primary.evidence_type
            if primary
            else None
        ),
        "evidence": (
            primary.evidence
            if primary
            else None
        ),
        "supporting_evidence": [
            evidence.to_dict()
            for evidence in result["supporting"]
        ],
    }