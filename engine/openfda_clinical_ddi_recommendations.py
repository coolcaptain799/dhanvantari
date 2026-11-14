
import re

from engine.adme_evidence import ADMEEvidence


def extract_openfda_clinical_recommendations(
    source_records
):
    """
    Extract explicit avoid-concomitant-use recommendations.

    Only recommendations matching the original drug pair
    are accepted.
    """

    if not isinstance(source_records, list):
        return {
            "status": "error",
            "reason": "source_records must be a list.",
            "individual_interactions": []
        }

    pattern = re.compile(
        r"Avoid\s+concomitant\s+use\s+of\s+"
        r"(?P<drug_a>[A-Za-z][A-Za-z0-9 -]*?)"
        r"\s+with\s+"
        r"(?P<drug_b>[A-Za-z][A-Za-z0-9 -]*?)"
        r"(?=[.;:]|$)",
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

        expected_perpetrator = str(
            source_data.get("perpetrator_drug", "")
        ).strip().lower()

        expected_affected = str(
            source_data.get("affected_drug", "")
        ).strip().lower()

        if not expected_perpetrator or not expected_affected:
            continue

        expected_pair = {
            expected_perpetrator,
            expected_affected
        }

        for match in pattern.finditer(statement):

            drug_a = match.group("drug_a").strip()
            drug_b = match.group("drug_b").strip()

            extracted_pair = {
                drug_a.lower(),
                drug_b.lower()
            }

            # Reject recommendations involving another drug pair.
            if extracted_pair != expected_pair:
                continue

            recommendation_text = match.group(0).strip()

            evidence = {
                "source": "openFDA",
                "perpetrator_drug": source_data.get(
                    "perpetrator_drug"
                ),
                "affected_drug": source_data.get(
                    "affected_drug"
                ),
                "recommendation_type": "avoid_concomitant_use",
                "recommendation": recommendation_text,
                "evidence_type": "regulatory_recommendation",
                "source_entry_index": source_data.get(
                    "source_entry_index"
                ),
                "original_statement": statement
            }

            evidence_records.append(
                ADMEEvidence(
                    value=recommendation_text,
                    unit=None,
                    source="openFDA",
                    source_priority=2,
                    evidence_type="regulatory_recommendation",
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
