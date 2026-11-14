
import re

from engine.adme_evidence import ADMEEvidence


def extract_openfda_clinical_pk_evidence(
    source_records
):
    """
    Extract explicitly reported AUC fold-changes
    from openFDA clinical DDI source entries.

    This version supports:
        - Systemic exposure of the affected drug
        - Combined exposure of the drug and active metabolites

    It does not infer unreported measurements.
    """

    if not isinstance(source_records, list):
        return {
            "status": "error",
            "reason": "source_records must be a list.",
            "individual_interactions": []
        }

    patterns = [
        {
            "endpoint": "systemic_auc",
            "analyte_scope": "parent_drug",
            "pattern": (
                r"systemic\s+exposure\s*\(AUC\)\s*"
                r"of\s+(?P<drug>[A-Za-z][A-Za-z0-9 -]*)"
                r"\s+was\s+approximately\s+"
                r"(?P<value>\d+(?:\.\d+)?)-fold\s+higher"
            )
        },
        {
            "endpoint": "combined_auc",
            "analyte_scope": "parent_drug_and_active_metabolites",
            "pattern": (
                r"combined\s+exposure\s*\(AUC\)\s*"
                r"of\s+(?P<drug>[A-Za-z][A-Za-z0-9 -]*)"
                r"\s+and\s+its\s+active\s+metabolites"
                r"\s+was\s+approximately\s+"
                r"(?P<value>\d+(?:\.\d+)?)-fold\s+higher"
            )
        }
    ]

    evidence_records = []

    for source_record in source_records:

        if not hasattr(source_record, "evidence"):
            continue

        source_data = source_record.evidence

        if not isinstance(source_data, dict):
            continue

        statement = source_data.get(
            "original_statement",
            ""
        )

        if not isinstance(statement, str):
            continue

        for definition in patterns:

            match = re.search(
                definition["pattern"],
                statement,
                flags=re.IGNORECASE
            )

            if not match:
                continue

            affected_drug = match.group("drug").strip()
            value = match.group("value")

            evidence = {
                "source": "openFDA",
                "perpetrator_drug": source_data.get(
                    "perpetrator_drug"
                ),
                "affected_drug": affected_drug,
                "interaction_category": "pharmacokinetic",
                "endpoint": definition["endpoint"],
                "analyte_scope": definition["analyte_scope"],
                "outcome_measure": "AUC",
                "outcome_value": float(value),
                "outcome_unit": "fold",
                "direction": "increased",
                "source_entry_index": source_data.get(
                    "source_entry_index"
                ),
                "original_statement": statement
            }

            evidence_records.append(
                ADMEEvidence(
                    value=value,
                    unit="fold",
                    source="openFDA",
                    source_priority=2,
                    evidence_type="clinical_pk_outcome",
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
        "evidence_count": len(evidence_records),
        "individual_interactions": evidence_records
    }
