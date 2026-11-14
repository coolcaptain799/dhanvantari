from engine.adme_schema import ADME_SCHEMA


def _get_all_fields():
    """
    Return every field in the frozen ADME schema
    using section.field notation.
    """

    fields = []

    for section, section_fields in ADME_SCHEMA.items():
        for field in section_fields:
            fields.append(f"{section}.{field}")

    return fields


def aggregate_evidence(*evidence_sources):
    """
    Combine evidence from multiple validated source adapters.

    Each argument should be a dictionary:

        {
            "absorption.bioavailability": ADMEEvidence(...),
            "elimination.half_life": ADMEEvidence(...),
        }

    Evidence is grouped field-by-field.

    No values are selected, averaged, modified, or discarded here.
    Source priority selection is handled later by the correlator.
    """

    aggregated = {}

    for field in _get_all_fields():
        aggregated[field] = []

    for source_evidence in evidence_sources:

        if not source_evidence:
            continue

        for field, evidence in source_evidence.items():

            if field not in aggregated:
                continue

            if evidence is None:
                continue

            if isinstance(evidence, list):
                for item in evidence:
                    if item is not None:
                        aggregated[field].append(item)
            else:
                aggregated[field].append(evidence)

    return aggregated