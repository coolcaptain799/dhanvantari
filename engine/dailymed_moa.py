"""
DailyMed Mechanism of Action Evidence Mapping

Converts explicit DailyMed Mechanism of Action extraction
into the shared ADMEEvidence representation.

Rules:
- Use only explicitly extracted DailyMed MoA text.
- Preserve source wording.
- Preserve DailyMed provenance.
- Do not infer mechanisms.
- Do not modify the frozen ADME/PK pipeline.
"""

from engine.adme_evidence import create_evidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "regulatory_label"


def _build_provenance():
    """
    Build stable provenance for DailyMed MoA evidence.
    """

    return {
        "section": "12.1 Mechanism of Action",
        "source": SOURCE,
    }


def map_dailymed_moa_to_evidence(dailymed_pd):
    """
    Convert DailyMed pharmacodynamics extraction output
    into shared ADMEEvidence.

    Parameters
    ----------
    dailymed_pd : dict
        Output from get_pharmacodynamics_from_sections().

    Returns
    -------
    dict
        Stable DailyMed MoA evidence structure.
    """

    result = {
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "status": "no_evidence",
        "mechanism_count": 0,
        "mechanisms": [],
    }

    if not isinstance(dailymed_pd, dict):
        return result

    mechanism = dailymed_pd.get("mechanism_of_action")

    if not mechanism:
        return result

    evidence = create_evidence(
        value=mechanism,
        unit=None,
        source=SOURCE,
        source_priority=SOURCE_PRIORITY,
        evidence_type=EVIDENCE_TYPE,
        evidence=_build_provenance(),
    )

    result["status"] = "success"
    result["mechanism_count"] = 1
    result["mechanisms"] = [evidence]

    return result


__all__ = [
    "SOURCE",
    "SOURCE_PRIORITY",
    "EVIDENCE_TYPE",
    "map_dailymed_moa_to_evidence",
]