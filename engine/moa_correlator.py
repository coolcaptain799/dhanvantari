"""
Mechanism of Action Evidence Correlator

Combines explicit MoA evidence from multiple sources.

Rules:
- Preserve all source evidence.
- Do not infer mechanisms.
- Do not force agreement between sources.
- Absence of evidence is not contradiction.
- Do not assign a universal primary source.
- Keep source provenance intact.
"""

SOURCE_ORDER = (
    "DailyMed",
    "PubChem",
    "ChEMBL",
)


def _extract_mechanisms(source_result):
    if not isinstance(source_result, dict):
        return []

    mechanisms = source_result.get("mechanisms")

    if not isinstance(mechanisms, list):
        return []

    return [
        mechanism
        for mechanism in mechanisms
        if mechanism is not None
    ]


def _source_has_evidence(source_result):
    if not isinstance(source_result, dict):
        return False

    return bool(_extract_mechanisms(source_result))


def correlate_moa_evidence(
    dailymed=None,
    pubchem=None,
    chembl=None,
):
    """
    Correlate explicit MoA evidence from available sources.

    Returns a stable structure containing:
    - overall status
    - total evidence count
    - evidence grouped by source
    - source availability
    - whether any source reports evidence
    """

    source_results = {
        "DailyMed": dailymed,
        "PubChem": pubchem,
        "ChEMBL": chembl,
    }

    evidence_by_source = {}
    source_status = {}

    total_evidence = 0

    for source in SOURCE_ORDER:
        result = source_results.get(source)

        mechanisms = _extract_mechanisms(result)

        evidence_by_source[source] = mechanisms
        source_status[source] = {
            "available": isinstance(result, dict),
            "has_evidence": bool(mechanisms),
            "evidence_count": len(mechanisms),
        }

        total_evidence += len(mechanisms)

    if total_evidence > 0:
        status = "success"
    else:
        status = "no_evidence"

    return {
        "status": status,
        "total_evidence": total_evidence,
        "evidence_by_source": evidence_by_source,
        "source_status": source_status,
    }


__all__ = [
    "correlate_moa_evidence",
]