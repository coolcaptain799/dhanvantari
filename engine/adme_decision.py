"""
ADME evidence decision engine.

This module:
- resolves primary and supporting evidence
- applies field-specific source policy
- preserves multi-source evidence
- performs field-aware comparison
- never averages or alters scientific values
"""

from engine.adme_normalizer import resolve_field
from engine.adme_comparison import compare_field_evidence


def decide_adme_field(
    candidates,
    field_name=None,
):
    """
    Make the final evidence decision for one ADME field.

    Rules:
    1. Remove invalid evidence through the existing resolver.
    2. Select primary evidence using field-specific source priority.
    3. Preserve all lower-priority evidence as supporting evidence.
    4. Calculate source-to-source comparison.
    5. Never average values.
    6. Never modify the original evidence.
    """

    if not candidates:
        return {
            "status": "no_evidence",
            "primary": None,
            "supporting": [],
            "comparison": {
                "status": "no_evidence",
                "source_count": 0,
                "sources": [],
                "values": [],
                "normalized_values": [],
                "pairwise_comparisons": [],
                "observed_difference": None,
            },
        }

    # Field-aware source-priority decision
    resolved = resolve_field(
        candidates,
        field_name=field_name,
    )

    primary = resolved["primary"]
    supporting = resolved["supporting"]

    # Field-aware multi-source comparison
    comparison = compare_field_evidence(
        candidates,
        field_name=field_name,
    )

    return {
        "status": comparison["status"],
        "primary": (
            primary.to_dict()
            if primary
            else None
        ),
        "supporting": [
            evidence.to_dict()
            for evidence in supporting
        ],
        "comparison": comparison,
    }


def decide_all_adme_fields(evidence_by_field):
    """
    Make evidence decisions for every field
    in the frozen ADME schema.
    """

    from engine.adme_schema import ADME_SCHEMA

    decisions = {}

    for section, fields in ADME_SCHEMA.items():

        for field in fields:

            flat_field = (
                f"{section}.{field}"
            )

            candidates = evidence_by_field.get(
                flat_field,
                [],
            )

            decisions[flat_field] = (
                decide_adme_field(
                    candidates,
                    field_name=flat_field,
                )
            )

    return decisions