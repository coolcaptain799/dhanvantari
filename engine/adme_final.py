from engine.adme_schema import ADME_SCHEMA


def build_final_adme(decisions):
    """
    Build the final ADME profile from field-level decisions.

    The frozen ADME schema is preserved.

    Each field contains:
        - primary
        - supporting
        - correlation_status

    No evidence is averaged, modified, or fabricated.
    """

    final_adme = {}

    for section, fields in ADME_SCHEMA.items():
        final_adme[section] = {}

        for field in fields:
            flat_field = f"{section}.{field}"

            decision = decisions.get(flat_field)

            if decision is None:
                final_adme[section][field] = {
                    "primary": None,
                    "supporting": [],
                    "correlation_status": "no_evidence",
                }
                continue

            final_adme[section][field] = {
                "primary": decision.get("primary"),
                "supporting": decision.get("supporting", []),
                "correlation_status": decision.get(
                    "status",
                    "no_evidence",
                ),
            }

    return final_adme