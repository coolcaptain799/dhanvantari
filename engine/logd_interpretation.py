"""
Interpretation utilities for experimental and non-experimental LogD observations.

This module summarizes observations without changing source values, averaging
measurements, or deciding which conflicting measurement is scientifically
correct. Comparisons are stratified by pH, method, source chemical-form label,
and evidence type.
"""

import math
from copy import deepcopy


INTERPRETATION_SCHEMA_VERSION = "1.0"


def _required_finite_number(observation, field):
    value = observation.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"Each LogD observation must contain a numeric {field!r}."
        )
    if not math.isfinite(float(value)):
        raise ValueError(
            f"Each LogD observation must contain a finite {field!r}."
        )
    return float(value)


def _category_key(value):
    """Normalize a category for grouping while retaining its display value."""
    if value is None or not str(value).strip():
        return ""
    return " ".join(str(value).split()).casefold()


def _display_category(value):
    if value is None or not str(value).strip():
        return "unspecified"
    return " ".join(str(value).split())


def _observation_sort_key(observation):
    return (
        float(observation["pH"]),
        _category_key(observation.get("method_type")),
        _category_key(observation.get("source_type")),
        _category_key(observation.get("evidence_type")),
        float(observation["value"]),
        str(observation.get("reference_raw") or ""),
        str(observation.get("source_doi") or ""),
    )


def interpret_logd_observations(observations):
    """
    Build a transparent interpretation of LogD observations.

    Grouping dimensions:
      - exact numeric pH
      - measurement method
      - source-provided chemical-form classification (e.g. Acid/Base)
      - evidence type (experimental/predicted/calculated)

    Different methods, pH values, chemical-form labels, or evidence types
    are not merged into the same comparison group.

    Conflicts are reported when a comparison group contains more than one
    distinct recorded LogD value. No mean, median, preferred value, or
    scientific winner is calculated.
    """
    if not isinstance(observations, (list, tuple)):
        raise TypeError("observations must be a list or tuple.")

    groups = {}

    for index, original in enumerate(observations):
        if not isinstance(original, dict):
            raise ValueError(
                f"Observation at index {index} must be a dictionary."
            )

        value = _required_finite_number(original, "value")
        ph = _required_finite_number(original, "pH")

        method = original.get("method_type")
        source_type = original.get("source_type")
        evidence_type = original.get("evidence_type") or "unspecified"

        key = (
            ph,
            _category_key(method),
            _category_key(source_type),
            _category_key(evidence_type),
        )

        if key not in groups:
            groups[key] = {
                "pH": ph,
                "method_type": _display_category(method),
                "source_type": _display_category(source_type),
                "evidence_type": _display_category(evidence_type),
                "observations": [],
            }

        item = deepcopy(original)
        # Use validated numeric representations in the interpretation copy;
        # the caller's source records are never mutated.
        item["value"] = value
        item["pH"] = ph
        groups[key]["observations"].append(item)

    interpreted_groups = []
    conflicting_group_count = 0
    review_observation_count = 0

    for group in groups.values():
        group_observations = sorted(
            group["observations"], key=_observation_sort_key
        )
        distinct_values = sorted({
            observation["value"] for observation in group_observations
        })
        has_conflict = len(distinct_values) > 1

        if has_conflict:
            conflicting_group_count += 1

        for observation in group_observations:
            if observation.get("quality_status") == "review_required":
                review_observation_count += 1

        interpreted_groups.append({
            "pH": group["pH"],
            "method_type": group["method_type"],
            "source_type": group["source_type"],
            "evidence_type": group["evidence_type"],
            "observation_count": len(group_observations),
            "distinct_value_count": len(distinct_values),
            "recorded_values": distinct_values,
            "conflict_status": (
                "conflicting_values" if has_conflict else "no_conflict_detected"
            ),
            "interpretation_note": (
                "Multiple distinct values occur within this pH, method, "
                "chemical-form and evidence-type group. All source "
                "observations are retained; no value is selected or averaged."
                if has_conflict
                else "No differing LogD values were detected within this group."
            ),
            "observations": group_observations,
        })

    interpreted_groups.sort(
        key=lambda group: (
            group["pH"],
            _category_key(group["method_type"]),
            _category_key(group["source_type"]),
            _category_key(group["evidence_type"]),
        )
    )

    return {
        "schema_version": INTERPRETATION_SCHEMA_VERSION,
        "status": "assessed" if observations else "no_observations",
        "summary": {
            "observation_count": len(observations),
            "comparison_group_count": len(interpreted_groups),
            "conflicting_group_count": conflicting_group_count,
            "review_required_observation_count": review_observation_count,
            "averaging_performed": False,
            "preferred_value_selected": False,
        },
        "groups": interpreted_groups,
        "limitations": [
            "A detected conflict is a difference between recorded values, "
            "not proof that any measurement is erroneous.",
            "Different pH values, methods, chemical-form labels and evidence "
            "types are kept in separate comparison groups.",
            "Source-provided Acid/Base labels are preserved as reported and "
            "are not independently reclassified.",
            "This module does not establish chemical-form equivalence or "
            "select the scientifically correct measurement.",
        ],
    }