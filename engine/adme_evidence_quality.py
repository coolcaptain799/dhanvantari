"""
ADME evidence quality and context scoring.

This module evaluates how specifically an evidence value describes
the context of an ADME observation.

It does NOT:
- determine whether evidence is scientifically true
- compare numerical values
- replace source-specific policy
- retrieve external data
- modify evidence objects

It provides transparent, rule-based signals that can be used
as a tie-breaker when multiple sources have equal field priority.
"""

import re


# ------------------------------------------------------------------
# Context signal definitions
# ------------------------------------------------------------------

CONTEXT_PATTERNS = {
    "route": [
        r"\bintravenous\b",
        r"\biv\b",
        r"\boral\b",
        r"\bpo\b",
        r"\bintramuscular\b",
        r"\bim\b",
        r"\bsubcutaneous\b",
        r"\bsc\b",
        r"\btopical\b",
        r"\btransdermal\b",
        r"\binhaled\b",
        r"\bintranasal\b",
    ],

    "dose": [
        r"\b\d+(?:\.\d+)?\s*(?:mg/kg|mg/day|mcg/kg|mcg/day|µg/kg|µg/day|mg|g|mcg|µg|ng|kg)\b",
    ],

    "population": [
        r"\badults?\b",
        r"\badult patients?\b",
        r"\bchildren\b",
        r"\bpediatric\b",
        r"\bpaediatric\b",
        r"\bgeriatric\b",
        r"\belderly\b",
        r"\bpatients?\b",
    ],

    "species": [
        r"\bhuman\b",
        r"\bhumans\b",
        r"\bpeople\b",
        r"\bcats?\b",
        r"\bfelines?\b",
        r"\bdogs?\b",
        r"\bcanines?\b",
        r"\brats?\b",
        r"\bmice?\b",
        r"\bmouse\b",
        r"\brabbits?\b",
        r"\bmonkeys?\b",
        r"\bprimates?\b",
        r"\banimals?\b",
    ],

    "drug_entity": [
        r"\baspirin\b",
        r"\bacetylsalicylic acid\b",
        r"\basa\b",
        r"\bsalicylate\b",
        r"\bsalicylic acid\b",
    ],

    "metabolite_context": [
        r"\bmetabolite\b",
        r"\bmetabolites\b",
        r"\bactive metabolite\b",
        r"\binactive metabolite\b",
        r"\bconjugate\b",
        r"\bconjugates\b",
    ],

    "concentration_context": [
        r"\bconcentration\b",
        r"\bconcentrations\b",
        r"\bhigh concentrations?\b",
        r"\blow concentrations?\b",
        r"\bplasma concentration\b",
        r"\bserum concentration\b",
    ],

    "clinical_context": [
        r"\btherapeutic\b",
        r"\btherapeutic dose\b",
        r"\boverdose\b",
        r"\btoxicity\b",
        r"\btoxic\b",
        r"\bsteady[- ]state\b",
        r"\bsingle dose\b",
        r"\bmultiple dose\b",
    ],

    "food_context": [
        r"\bfood\b",
        r"\bmeal\b",
        r"\bfed\b",
        r"\bfasted\b",
        r"\bfasting\b",
    ],

    "formulation": [
        r"\btablet\b",
        r"\bcapsule\b",
        r"\bsolution\b",
        r"\bsuspension\b",
        r"\binjection\b",
        r"\binfusion\b",
        r"\bpatch\b",
        r"\bcream\b",
        r"\bointment\b",
    ],
}


def _safe_text(value):
    """
    Convert an evidence value to searchable text.
    """
    if value is None:
        return ""

    if isinstance(value, (list, tuple)):
        return " ".join(str(item) for item in value)

    return str(value)


def extract_context_signals(value):
    """
    Extract transparent contextual signals from an evidence value.

    Returns a dictionary containing the detected context categories.
    """
    text = _safe_text(value).lower()

    signals = {}

    for category, patterns in CONTEXT_PATTERNS.items():
        detected = []

        for pattern in patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                detected.append(pattern)

        if detected:
            signals[category] = detected

    return signals


def score_evidence_context(value):
    """
    Score contextual specificity.

    The score is intentionally simple and explainable.

    Each distinct context category contributes one point.
    The score therefore reflects the breadth of explicit context,
    not scientific correctness.
    """
    signals = extract_context_signals(value)

    score = len(signals)

    return {
        "score": score,
        "signals": list(signals.keys()),
        "details": signals,
    }


def compare_evidence_context(first, second):
    """
    Compare contextual specificity between two evidence objects.

    Returns:
        "first_more_specific"
        "second_more_specific"
        "equal"
    """
    first_result = score_evidence_context(first.value)
    second_result = score_evidence_context(second.value)

    if first_result["score"] > second_result["score"]:
        comparison = "first_more_specific"
    elif second_result["score"] > first_result["score"]:
        comparison = "second_more_specific"
    else:
        comparison = "equal"

    return {
        "comparison": comparison,
        "first": first_result,
        "second": second_result,
    }