
"""
ADME evidence and provenance model.

Every extracted evidence value can carry:
- value
- unit
- source
- source priority
- evidence type
- evidence text or structured provenance metadata
"""

from dataclasses import dataclass, asdict


@dataclass
class ADMEEvidence:
    value: object
    unit: str | None
    source: str
    source_priority: int
    evidence_type: str
    evidence: dict | str | None = None

    def to_dict(self):
        return asdict(self)


EVIDENCE_TYPES = {
    "curated",
    "regulatory_label",
    "experimental",
    "literature",
    "calculated",
    "predicted",
    "unknown",
}


def create_evidence(
    value,
    unit,
    source,
    source_priority,
    evidence_type,
    evidence=None,
):
    """
    Create a standardized evidence record.

    Evidence may contain original text or structured
    provenance metadata.
    """

    if evidence_type not in EVIDENCE_TYPES:
        evidence_type = "unknown"

    return ADMEEvidence(
        value=value,
        unit=unit,
        source=source,
        source_priority=source_priority,
        evidence_type=evidence_type,
        evidence=evidence,
    )


def evidence_to_dict(evidence):
    """
    Convert an ADMEEvidence object into a normal dictionary.
    """

    if isinstance(evidence, ADMEEvidence):
        return evidence.to_dict()

    return evidence
