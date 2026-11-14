
from engine.adme_evidence import ADMEEvidence


def _get_single_generic_name(raw_record):
    """
    Return the single generic drug name from an openFDA record.

    Combination products are not decomposed.
    """

    openfda_data = raw_record.get("openfda", {})

    generic_names = openfda_data.get("generic_name", [])

    if not isinstance(generic_names, list):
        return None

    normalized_names = [
        str(name).strip()
        for name in generic_names
        if name and str(name).strip()
    ]

    if len(normalized_names) != 1:
        return None

    return normalized_names[0]


def extract_openfda_clinical_ddi_evidence(
    raw_record,
    affected_drug
):
    """
    Extract original openFDA drug-interaction entries
    containing a specified affected drug.

    This first version preserves complete source entries.
    It does not yet infer clinical outcomes, mechanisms,
    severity, or recommendations.
    """

    if not isinstance(raw_record, dict):
        return {
            "status": "error",
            "reason": "Invalid openFDA record.",
            "individual_interactions": []
        }

    if not affected_drug or not str(affected_drug).strip():
        return {
            "status": "error",
            "reason": "Affected drug is required.",
            "individual_interactions": []
        }

    perpetrator_drug = _get_single_generic_name(raw_record)

    if not perpetrator_drug:
        return {
            "status": "identity_unavailable",
            "reason": (
                "A single generic drug identity "
                "could not be established."
            ),
            "individual_interactions": []
        }

    source_entries = raw_record.get(
        "drug_interactions",
        []
    )

    if isinstance(source_entries, str):
        source_entries = [source_entries]

    if not isinstance(source_entries, list):
        return {
            "status": "invalid_source_format",
            "reason": (
                "drug_interactions must be a list or string."
            ),
            "individual_interactions": []
        }

    target = str(affected_drug).strip().lower()

    evidence_records = []

    for index, entry in enumerate(source_entries):

        if not isinstance(entry, str):
            continue

        if target not in entry.lower():
            continue

        if entry.strip().lower().startswith(
            "drug interaction studies"
        ):
            section_type = "drug_interaction_studies"

        elif entry.strip().lower().startswith(
            "drug interactions"
        ):
            section_type = "drug_interactions"

        else:
            section_type = "other_drug_interactions_entry"

        evidence = {
            "source": "openFDA",
            "section": section_type,
            "source_entry_index": index,
            "perpetrator_drug": perpetrator_drug,
            "affected_drug": str(affected_drug).strip(),
            "evidence_type": "clinical_ddi_source_entry",
            "original_statement": entry
        }

        evidence_records.append(
            ADMEEvidence(
                value=str(affected_drug).strip(),
                unit=None,
                source="openFDA",
                source_priority=2,
                evidence_type="clinical_ddi_source_entry",
                evidence=evidence
            )
        )

    return {
        "status": (
            "success"
            if evidence_records
            else "no_matching_evidence"
        ),
        "source": "openFDA",
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": str(affected_drug).strip(),
        "evidence_count": len(evidence_records),
        "individual_interactions": evidence_records
    }
