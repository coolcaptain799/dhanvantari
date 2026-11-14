
import re

from engine.adme_evidence import ADMEEvidence


def extract_openfda_dose_adjustment_evidence(
    source_records
):
    """
    Extract explicit dose-adjustment recommendations
    matching the original drug pair.

    Supports both:
        - Dose adjustment
        - Dosage adjustment
    """

    if not isinstance(source_records, list):
        return {
            "status": "error",
            "reason": "source_records must be a list.",
            "individual_interactions": []
        }

    pattern = re.compile(
        r"Dos(?:e|age)\s+adjustment\s+of\s+"
        r"(?P<affected_drug>[A-Za-z][A-Za-z0-9 -]*?)"
        r"\s+may\s+be\s+necessary",
        flags=re.IGNORECASE
    )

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

        expected_affected = str(
            source_data.get("affected_drug", "")
        ).strip().lower()

        expected_perpetrator = str(
            source_data.get("perpetrator_drug", "")
        ).strip()

        if not expected_affected or not expected_perpetrator:
            continue

        for match in pattern.finditer(statement):

            affected_drug = (
                match.group("affected_drug").strip()
            )

            if affected_drug.lower() != expected_affected:
                continue

            recommendation = match.group(0).strip()

            evidence = {
                "source": "openFDA",
                "perpetrator_drug": expected_perpetrator,
                "affected_drug": affected_drug,
                "recommendation_type": "dose_adjustment",
                "recommendation": recommendation,
                "dose_value": None,
                "dose_unit": None,
                "source_entry_index": source_data.get(
                    "source_entry_index"
                ),
                "original_statement": statement
            }

            evidence_records.append(
                ADMEEvidence(
                    value=recommendation,
                    unit=None,
                    source="openFDA",
                    source_priority=2,
                    evidence_type="dose_adjustment_recommendation",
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
