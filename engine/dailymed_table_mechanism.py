
import re
import xml.etree.ElementTree as ET

from engine.adme_evidence import ADMEEvidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "regulatory_label"

ENZYME_PATTERN = re.compile(
    r"(?:(strong|moderate|weak)\s+)?"
    r"(CYP(?:2C19|2C9|3A4|3A))",
    re.IGNORECASE
)


def _local_name(tag):
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _text(element):
    return " ".join(
        "".join(element.itertext()).split()
    )


def _extract_inhibitor_classifications(statement):
    """
    Extract explicit CYP inhibitor classifications.

    A preceding strength is inherited by coordinated
    CYP enzymes when the source omits repeating it.

    Example:
        Strong CYP2C19, moderate CYP2C9 and CYP3A inhibitor

    Produces:
        CYP2C19 -> strong
        CYP2C9  -> moderate
        CYP3A   -> moderate
    """

    if not statement:
        return []

    if not re.search(r"\binhibitor\b", statement, re.I):
        return []

    matches = list(ENZYME_PATTERN.finditer(statement))

    results = []
    current_strength = None

    for match in matches:

        explicit_strength = match.group(1)
        enzyme = match.group(2).upper()

        if explicit_strength:
            current_strength = explicit_strength.lower()

        if current_strength is None:
            continue

        results.append({
            "enzyme": enzyme,
            "inhibitor_strength": current_strength
        })

    return results


def extract_dailymed_table_mechanism_evidence(
    raw_xml,
    perpetrator_drug,
    affected_drug,
    setid=None
):
    """
    Extract explicit CYP inhibitor classifications from
    a DailyMed clinical pharmacokinetic interaction table.

    Only inhibitor classifications are extracted.
    Inducers and non-CYP interaction categories are excluded.

    No CYP enzyme identity or inhibitor strength is inferred
    beyond the explicit coordinated wording in the source.
    """

    if not isinstance(raw_xml, str) or not raw_xml.strip():
        return {
            "status": "error",
            "reason": "raw_xml must be a non-empty string.",
            "individual_interactions": [],
            "evidence_count": 0
        }

    if not perpetrator_drug or not affected_drug:
        return {
            "status": "error",
            "reason": "Both drug identities are required.",
            "individual_interactions": [],
            "evidence_count": 0
        }

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as error:
        return {
            "status": "xml_parse_error",
            "reason": str(error),
            "individual_interactions": [],
            "evidence_count": 0
        }

    matching_tables = []

    for table in root.iter():

        if _local_name(table.tag) != "table":
            continue

        caption = next(
            (
                _text(child)
                for child in table
                if _local_name(child.tag) == "caption"
            ),
            ""
        )

        if (
            "change in pharmacokinetics" in caption.casefold()
            and "combined exposure" in caption.casefold()
        ):
            matching_tables.append(table)

    if len(matching_tables) != 1:
        return {
            "status": (
                "ambiguous_table"
                if len(matching_tables) > 1
                else "no_matching_table"
            ),
            "individual_interactions": [],
            "evidence_count": 0
        }

    table = matching_tables[0]
    matching_rows = []

    for row in table.iter():

        if _local_name(row.tag) != "tr":
            continue

        cells = [
            child
            for child in row
            if _local_name(child.tag) in ("td", "th")
        ]

        if not cells:
            continue

        first_cell = _text(cells[0])

        if ":" not in first_cell:
            continue

        classification_text, drug_text = first_cell.split(
            ":",
            1
        )

        if (
            perpetrator_drug.casefold()
            not in drug_text.casefold()
        ):
            continue

        if not re.search(
            r"\binhibitor\b",
            classification_text,
            re.IGNORECASE
        ):
            continue

        matching_rows.append({
            "classification": classification_text.strip(),
            "drug_text": drug_text.strip(),
            "original_statement": first_cell
        })

    if len(matching_rows) != 1:
        return {
            "status": (
                "ambiguous_drug_row"
                if len(matching_rows) > 1
                else "no_matching_inhibitor_row"
            ),
            "individual_interactions": [],
            "evidence_count": 0
        }

    row = matching_rows[0]

    classifications = _extract_inhibitor_classifications(
        row["classification"]
    )

    evidence_records = []

    for item in classifications:

        evidence = {
            "source": SOURCE,
            "source_section": "Table 6",
            "perpetrator_drug": perpetrator_drug,
            "affected_drug": affected_drug,
            "interacting_drug": perpetrator_drug,
            "interaction_type": "inhibitor",
            "enzyme": item["enzyme"],
            "inhibitor_strength": item["inhibitor_strength"],
            "original_statement": row["original_statement"]
        }

        if setid:
            evidence["setid"] = setid

        evidence_records.append(
            ADMEEvidence(
                value=perpetrator_drug,
                unit=None,
                source=SOURCE,
                source_priority=SOURCE_PRIORITY,
                evidence_type=EVIDENCE_TYPE,
                evidence=evidence
            )
        )

    return {
        "status": (
            "success"
            if evidence_records
            else "no_matching_inhibitor_evidence"
        ),
        "source": SOURCE,
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": affected_drug,
        "evidence_count": len(evidence_records),
        "individual_interactions": evidence_records
    }


__all__ = [
    "extract_dailymed_table_mechanism_evidence"
]
