from engine.adme_schema import ADME_SCHEMA
from engine.adme_decision import decide_all_adme_fields


def _get_all_fields(schema):
    """
    Return every field in the frozen ADME schema
    using section.field notation.
    """

    fields = []

    for section, section_fields in schema.items():

        for field in section_fields:

            fields.append(
                f"{section}.{field}"
            )

    return fields


def correlate_adme_evidence(
    evidence_by_field,
):
    """
    Correlate ADME evidence field-by-field.

    For every frozen ADME field:

    1. Select primary evidence using source priority.
    2. Preserve lower-priority evidence as supporting evidence.
    3. Compare available source evidence.
    4. Assign the field-level correlation status.

    No values are averaged, fabricated, or modified.
    """

    decisions = decide_all_adme_fields(
        evidence_by_field
    )

    return decisions