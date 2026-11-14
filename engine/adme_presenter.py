from engine.adme_schema import ADME_SCHEMA


SOURCE_NOTE = (
    "Sources contributing to this ADME profile: "
    "PubChem, DailyMed, "
    "and other validated sources as applicable."
)


LIMITATIONS_NOTE = (
    "NOTE: ADME information is compiled from multiple validated sources. "
    "Differences between reported values may occur because of different "
    "studies and patient populations, dose and formulation, fed vs. fasting "
    "conditions, species differences, analytical methods, healthy vs. "
    "disease populations, different definitions or calculation methods, "
    "and new evidence becoming available. Values are selected and "
    "correlated according to the most appropriate available source and "
    "standard/reference conditions where applicable. Significant "
    "differences or uncertainty are not artificially averaged or hidden."
)


FIELD_LABELS = {
    "absorption": {
        "bioavailability": "Bioavailability",
        "tmax": "Time to Peak Concentration (Tmax)",
        "cmax": "Maximum Concentration (Cmax)",
        "food_effect": "Food Effect",
        "absorption_rate_mechanism": "Absorption Rate / Mechanism",
    },
    "distribution": {
        "plasma_protein_binding": "Plasma Protein Binding",
        "volume_of_distribution": "Volume of Distribution",
        "tissue_distribution": "Tissue Distribution",
        "bbb_penetration": "Blood-Brain Barrier Penetration",
        "other_distribution_information": (
            "Other Distribution Information"
        ),
    },
    "metabolism": {
        "metabolic_pathways": "Metabolic Pathways",
        "metabolizing_enzymes": "Metabolizing Enzymes",
        "active_metabolites": "Active Metabolites",
        "inactive_metabolites": "Inactive Metabolites",
        "drug_drug_metabolism_interactions": (
            "Drug-Drug Metabolism Interactions"
        ),
    },
    "elimination": {
        "half_life": "Half-Life",
        "clearance": "Clearance",
        "renal_excretion": "Renal Excretion",
        "fecal_biliary_excretion": (
            "Fecal / Biliary Excretion"
        ),
        "percent_excreted_unchanged": (
            "Percent Excreted Unchanged"
        ),
        "route_of_elimination": "Route of Elimination",
    },
}


STATUS_LABELS = {
    "agreement": "Agreement",
    "qualitative_agreement": "Qualitative agreement",
    "qualitative_context_difference": (
        "Qualitative context difference"
    ),
    "difference": "Source difference",
    "mixed": "Mixed source agreement",
    "unit_context_incompatible": (
        "Unit/context incompatible"
    ),
    "single_source": "Single source",
    "no_evidence": "No evidence available",
}


def _format_value(primary):
    """
    Format the primary evidence for user-facing display.

    Important:
    The underlying evidence is never modified.

    If the source value already contains its unit, the unit is
    not appended a second time.
    """

    if not primary:
        return "Not available"

    value = primary.get("value")
    unit = primary.get("unit")

    if value is None:
        return "Not available"

    value_text = str(value).strip()

    if not unit:
        return value_text

    unit_text = str(unit).strip()

    if not unit_text:
        return value_text

    # Avoid duplicate units when the source value already contains
    # the same unit.
    if value_text.lower().endswith(unit_text.lower()):
        return value_text

    return f"{value_text} {unit_text}"


def _format_supporting(supporting):
    """
    Format supporting evidence for user-facing display.

    The original evidence object remains unchanged.
    """

    if not supporting:
        return []

    output = []

    for evidence in supporting:

        value = evidence.get("value")
        unit = evidence.get("unit")
        source = evidence.get("source", "Unknown source")

        if value is None:
            continue

        value_text = str(value).strip()

        if unit:
            unit_text = str(unit).strip()

            if unit_text and not value_text.lower().endswith(
                unit_text.lower()
            ):
                formatted_value = (
                    f"{value_text} {unit_text}"
                )
            else:
                formatted_value = value_text

        else:
            formatted_value = value_text

        output.append(
            {
                "value": formatted_value,
                "source": source,
                "evidence_type": evidence.get(
                    "evidence_type"
                ),
                "evidence": evidence.get("evidence"),
            }
        )

    return output


def present_adme(final_adme):
    """
    Convert the validated internal ADME structure into a
    clean user-facing presentation structure.

    This function does not:

        - change values
        - average values
        - select new evidence
        - modify source priority
        - fabricate missing information

    It only formats already-selected ADME decisions.
    """

    presentation = {
        "absorption": [],
        "distribution": [],
        "metabolism": [],
        "elimination": [],
        "sources_note": SOURCE_NOTE,
        "limitations_note": LIMITATIONS_NOTE,
    }

    for section, fields in ADME_SCHEMA.items():

        for field in fields:

            result = final_adme.get(
                section,
                {}
            ).get(field)

            if result is None:
                result = {
                    "primary": None,
                    "supporting": [],
                    "correlation_status": "no_evidence",
                }

            primary = result.get("primary")
            supporting = result.get("supporting", [])
            status = result.get(
                "correlation_status",
                "no_evidence",
            )

            primary_source = None

            if primary:
                primary_source = primary.get("source")

            presentation[section].append(
                {
                    "field": field,
                    "label": FIELD_LABELS[section][field],
                    "value": _format_value(primary),
                    "primary_source": primary_source,
                    "supporting_evidence": (
                        _format_supporting(supporting)
                    ),
                    "correlation_status": status,
                    "correlation_label": STATUS_LABELS.get(
                        status,
                        status,
                    ),
                }
            )

    return presentation