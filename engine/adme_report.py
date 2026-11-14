from engine.adme_presenter import present_adme


SECTION_TITLES = {
    "absorption": "Absorption",
    "distribution": "Distribution",
    "metabolism": "Metabolism",
    "elimination": "Elimination",
}


def _format_supporting_evidence(items):
    if not items:
        return []

    output = []

    for item in items:
        source = item.get("source", "Unknown source")
        value = item.get("value")

        if value is None:
            continue

        output.append(
            {
                "source": source,
                "value": value,
                "evidence_type": item.get(
                    "evidence_type"
                ),
                "evidence": item.get(
                    "evidence"
                ),
            }
        )

    return output


def build_adme_report(final_adme):
    """
    Build a clean user-facing ADME report.

    This function is presentation-only.

    It does not:
        - change values
        - average values
        - select new evidence
        - change source priority
        - modify correlation decisions
        - fabricate missing information

    The validated final ADME remains the source of truth.
    """

    presentation = present_adme(final_adme)

    report = {
        "title": "ADME Profile",
        "sections": [],
        "sources_note": presentation.get(
            "sources_note"
        ),
        "limitations_note": presentation.get(
            "limitations_note"
        ),
    }

    for section_name in SECTION_TITLES:

        fields = presentation.get(
            section_name,
            []
        )

        section = {
            "section": section_name,
            "title": SECTION_TITLES[
                section_name
            ],
            "fields": [],
        }

        for field in fields:

            section["fields"].append(
                {
                    "field": field.get(
                        "field"
                    ),
                    "label": field.get(
                        "label"
                    ),
                    "value": field.get(
                        "value"
                    ),
                    "primary_source": field.get(
                        "primary_source"
                    ),
                    "correlation_status": field.get(
                        "correlation_status"
                    ),
                    "correlation_label": field.get(
                        "correlation_label"
                    ),
                    "supporting_evidence":
                        _format_supporting_evidence(
                            field.get(
                                "supporting_evidence",
                                []
                            )
                        ),
                }
            )

        report["sections"].append(
            section
        )

    return report