"""
DDI Cross-Source Correlator

Compares DDI evidence from independent sources.

Important:
    - Agreement is not assumed from absence.
    - Missing evidence is not contradiction.
    - Original evidence and provenance are preserved.
    - No clinical severity is inferred here.
"""


def correlate_ddi_evidence(
    primary_evidence,
    secondary_evidence
):
    """
    Compare two DDI evidence records.

    Supports:
        - ADMEEvidence objects
        - Dictionary-style evidence

    For ADMEEvidence objects, comparison fields
    are read from the nested `.evidence` dictionary.
    """

    if not primary_evidence:

        return {
            "status": "error",
            "result": "insufficient_evidence",
            "reason": "Primary DDI evidence is missing."
        }

    if not secondary_evidence:

        return {
            "status": "success",
            "result": "insufficient_evidence",
            "reason": "Secondary DDI evidence is missing.",
            "primary_evidence": primary_evidence,
            "secondary_evidence": None
        }

    # --------------------------------------------------------
    # Normalize primary evidence
    # --------------------------------------------------------

    if (
        hasattr(primary_evidence, "evidence")
        and isinstance(
            primary_evidence.evidence,
            dict
        )
    ):

        primary_data = (
            primary_evidence.evidence
        )

    elif isinstance(
        primary_evidence,
        dict
    ):

        primary_data = primary_evidence

    else:

        return {
            "status": "error",
            "result": "insufficient_evidence",
            "reason": (
                "Unsupported primary DDI evidence format."
            ),
            "primary_evidence": primary_evidence,
            "secondary_evidence": secondary_evidence
        }

    # --------------------------------------------------------
    # Normalize secondary evidence
    # --------------------------------------------------------

    if (
        hasattr(secondary_evidence, "evidence")
        and isinstance(
            secondary_evidence.evidence,
            dict
        )
    ):

        secondary_data = (
            secondary_evidence.evidence
        )

    elif isinstance(
        secondary_evidence,
        dict
    ):

        secondary_data = secondary_evidence

    else:

        return {
            "status": "error",
            "result": "insufficient_evidence",
            "reason": (
                "Unsupported secondary DDI evidence format."
            ),
            "primary_evidence": primary_evidence,
            "secondary_evidence": secondary_evidence
        }

    # --------------------------------------------------------
    # Extract comparison fields
    # --------------------------------------------------------

    primary_drug = (
        primary_data.get(
            "interacting_drug"
        )
    )

    secondary_drug = (
        secondary_data.get(
            "interacting_drug"
        )
    )

    primary_type = (
        primary_data.get(
            "interaction_type"
        )
    )

    secondary_type = (
        secondary_data.get(
            "interaction_type"
        )
    )

    primary_enzyme = (
        primary_data.get(
            "enzyme"
        )
    )

    secondary_enzyme = (
        secondary_data.get(
            "enzyme"
        )
    )

    # --------------------------------------------------------
    # Direct concordance
    # --------------------------------------------------------

    if (
        primary_drug
        and secondary_drug
        and primary_drug.lower()
        == secondary_drug.lower()
        and primary_type
        and secondary_type
        and primary_type.lower()
        == secondary_type.lower()
        and primary_enzyme
        and secondary_enzyme
        and primary_enzyme.lower()
        == secondary_enzyme.lower()
    ):

        return {
            "status": "success",
            "result": "direct_concordance",
            "primary_evidence": primary_evidence,
            "secondary_evidence": secondary_evidence
        }

    # --------------------------------------------------------
    # Partial concordance
    # --------------------------------------------------------

    if (
        primary_drug
        and secondary_drug
        and primary_drug.lower()
        == secondary_drug.lower()
    ):

        return {
            "status": "success",
            "result": "partial_concordance",
            "primary_evidence": primary_evidence,
            "secondary_evidence": secondary_evidence
        }

    # --------------------------------------------------------
    # Evidence present but not matching
    #
    # This is NOT automatically contradiction.
    # --------------------------------------------------------

    return {
        "status": "success",
        "result": "non_concordant",
        "primary_evidence": primary_evidence,
        "secondary_evidence": secondary_evidence
    }


__all__ = [
    "correlate_ddi_evidence"
]