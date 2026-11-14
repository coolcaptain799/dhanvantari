
import re

from engine.adme_evidence import ADMEEvidence


# Named subsection headings used to identify boundaries
# in openFDA narrative drug-interaction entries.
_HEADING_PATTERN = re.compile(
    r"(?<!\S)"
    r"(?P<heading>[A-Z][A-Za-z0-9(), /-]{1,55}?)"
    r"\s*:"
)


def _extract_relevant_subsections(statement, target_drug):
    """
    Split a narrative entry into named subsections.

    Return only subsections whose content explicitly
    mentions the requested drug.
    """

    matches = list(_HEADING_PATTERN.finditer(statement))

    if not matches:
        return []

    sections = []

    for index, match in enumerate(matches):

        start = match.start()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(statement)
        )

        heading = match.group("heading").strip()
        content = statement[match.end():end].strip()

        if target_drug.lower() not in content.lower():
            continue

        sections.append({
            "heading": heading,
            "content": content
        })

    return sections


def extract_openfda_monitoring_evidence(source_records):
    """
    Extract explicit monitoring recommendations from
    relevant named drug-interaction subsections.

    Preserves class-level identities and source wording.
    """

    if not isinstance(source_records, list):
        return {
            "status": "error",
            "reason": "source_records must be a list.",
            "individual_interactions": []
        }

    pattern = re.compile(
        r"Careful\s+monitoring\s+of\s+"
        r"(?P<parameter>.+?)"
        r"\s+in\s+patients\s+receiving\s+"
        r"(?P<perpetrator>fluconazole)"
        r"\s+and\s+"
        r"(?P<drug_class>.+?)"
        r"\s+is\s+recommended",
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

        target_drug = str(
            source_data.get("affected_drug", "")
        ).strip()

        if not target_drug:
            continue

        sections = _extract_relevant_subsections(
            statement,
            target_drug
        )

        for section in sections:

            content = section["content"]

            for match in pattern.finditer(content):

                parameter = match.group(
                    "parameter"
                ).strip()

                perpetrator = match.group(
                    "perpetrator"
                ).strip()

                drug_class = match.group(
                    "drug_class"
                ).strip()

                recommendation = match.group(0).strip()

                evidence = {
                    "source": "openFDA",
                    "perpetrator_drug": perpetrator,
                    "affected_drug": None,
                    "affected_drug_class": drug_class,
                    "source_query_drug_context": target_drug,
                    "monitoring_parameter": parameter,
                    "recommendation_type": "monitoring",
                    "recommendation": recommendation,
                    "source_section_heading": section["heading"],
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
                        evidence_type=(
                            "clinical_monitoring_recommendation"
                        ),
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
