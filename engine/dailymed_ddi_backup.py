"""
DailyMed Drug-Drug Interaction Evidence Extraction

Extracts explicit Drug Interactions evidence from DailyMed labels.

Rules:
- Preserve DailyMed wording.
- Preserve section provenance.
- Preserve structured table information when available.
- Do not infer severity.
- Do not infer clinical magnitude.
- Do not create unsupported interactions.
"""

import re
import xml.etree.ElementTree as ET

from engine.adme_evidence import create_evidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "regulatory_label"


def _clean_text(value):
    if value is None:
        return ""

    return " ".join(
        str(value).split()
    )


def _is_ddi_section(title):
    """
    Return True for explicit DailyMed Drug Interactions sections.

    Supported forms:
    - Drug Interactions
    - 7 Drug Interactions
    - 7.1 Drug Interactions
    - 7 DRUG INTERACTIONS
    - 8 Drug Interactions
    - other numbered Drug Interactions headings

    No unrelated section is accepted.
    """

    title = _clean_text(title)

    if not title:
        return False

    normalized = re.sub(
        r"^\d+(?:\.\d+)*\s+",
        "",
        title,
    ).strip()

    return normalized.lower() == "drug interactions"


def _extract_section_records(sections):
    """
    Extract explicit DailyMed Drug Interactions section evidence.
    """

    records = []

    if not isinstance(sections, list):
        return records

    for section in sections:

        if not isinstance(section, dict):
            continue

        title = _clean_text(
            section.get("title")
        )

        text = _clean_text(
            section.get("text")
        )

        if not _is_ddi_section(title):
            continue

        if not text:
            continue

        records.append(
            {
                "title": title,
                "text": text,
            }
        )

    return records


def _split_drug_list(value):
    """
    Convert an explicitly listed comma-separated drug list
    into individual names.

    No normalization or identity resolution is performed here.
    """

    value = _clean_text(value)

    if not value:
        return []

    return [
        item.strip()
        for item in value.split(",")
        if item.strip()
    ]


def _extract_cyp450_table_from_xml(xml_text):
    """
    Extract the explicit CYP450 interaction table from
    the raw DailyMed XML.

    Expected table structure:

        Enzyme | Inhibitors | Inducers

    Returns structured rows without inferring any
    additional relationships.
    """

    if not xml_text:
        return []

    try:
        root = ET.fromstring(
            xml_text
        )
    except (
        ET.ParseError,
        TypeError,
        ValueError,
    ):
        return []

    rows = []

    for table in root.iter():

        if not table.tag.lower().endswith(
            "table"
        ):
            continue

        table_text = _clean_text(
            "".join(
                table.itertext()
            )
        )

        if (
            "CYP450 Interactions with Warfarin"
            not in table_text
        ):
            continue

        for row in table.iter():

            if not row.tag.lower().endswith(
                "tr"
            ):
                continue

            cells = []

            for cell in row:

                tag = cell.tag.lower()

                if (
                    tag.endswith("th")
                    or tag.endswith("td")
                ):
                    cells.append(
                        _clean_text(
                            "".join(
                                cell.itertext()
                            )
                        )
                    )

            if len(cells) != 3:
                continue

            enzyme = cells[0]

            if enzyme.lower() == "enzyme":
                continue

            inhibitors = _split_drug_list(
                cells[1]
            )

            inducers = _split_drug_list(
                cells[2]
            )

            if not enzyme:
                continue

            rows.append(
                {
                    "enzyme": enzyme,
                    "inhibitors": inhibitors,
                    "inducers": inducers,
                }
            )

    return rows


def _build_narrative_cyp_interactions(
    section_records,
):
    """
    Extract explicit CYP inhibitor statements from
    DailyMed Drug Interactions narrative sections.

    Supported explicit patterns include:

        Ketoconazole is a potent CYP3A4 inhibitor.
        Fluconazole is a moderate CYP2C9 inhibitor.
        Drug X is a strong CYP3A4 inhibitor.

    Conservative rules:
    - Evaluate statements sentence-by-sentence.
    - The interacting drug must occur at the beginning
      of the matched sentence.
    - Only explicit inhibitor statements are accepted.
    - CYP mentions alone are not sufficient.
    - Metabolism statements are not treated as DDI claims.
    - No interaction severity is inferred.
    - No clinical magnitude is inferred.
    """

    interactions = []

    if not isinstance(
        section_records,
        list,
    ):
        return interactions

    sentence_pattern = re.compile(
        r"(?P<sentence>[^.!?]+(?:[.!?]|$))",
        flags=re.IGNORECASE,
    )

    inhibitor_pattern = re.compile(
        r"^\s*"
        r"(?P<drug>[A-Za-z][A-Za-z0-9./' -]*?)"
        r"\s+is\s+"
        r"(?:(?:a|an)\s+)?"
        r"(?:(?:potent|strong|moderate|weak)\s+)?"
        r"CYP(?P<enzyme>2C9|2C19|3A4)"
        r"\s+inhibitor\b",
        flags=re.IGNORECASE,
    )

    for section in section_records:

        if not isinstance(
            section,
            dict,
        ):
            continue

        title = section.get(
            "title"
        )

        text = section.get(
            "text"
        )

        if not text:
            continue

        for sentence_match in sentence_pattern.finditer(
            text
        ):

            sentence = _clean_text(
                sentence_match.group(
                    "sentence"
                )
            )

            if not sentence:
                continue

            match = inhibitor_pattern.match(
                sentence
            )

            if not match:
                continue

            drug = _clean_text(
                match.group("drug")
            )

            enzyme = (
                "CYP"
                + match.group("enzyme")
            )

            if not drug:
                continue

            interactions.append(
                {
                    "interacting_drug": drug,
                    "interaction_type": "inhibitor",
                    "enzyme": enzyme,
                    "section": title,
                    "statement": sentence,
                }
            )

    return interactions
    pattern = re.compile(
        r"\b"
        r"(?P<drug>[A-Za-z][A-Za-z0-9./' -]*?)"
        r"\s+is\s+"
        r"(?:(?:a|an)\s+)?"
        r"(?:(?:potent|strong|moderate|weak)\s+)?"
        r"CYP(?P<enzyme>2C9|2C19|3A4)"
        r"\s+inhibitor\b",
        flags=re.IGNORECASE,
    )

    for section in section_records:

        if not isinstance(
            section,
            dict,
        ):
            continue

        title = section.get(
            "title"
        )

        text = section.get(
            "text"
        )

        if not text:
            continue

        for match in pattern.finditer(
            text
        ):

            drug = _clean_text(
                match.group("drug")
            )

            enzyme = (
                "CYP"
                + match.group("enzyme")
            )

            statement = _clean_text(
                match.group(0)
            )

            if not drug:
                continue

            interactions.append(
                {
                    "interacting_drug": drug,
                    "interaction_type": "inhibitor",
                    "enzyme": enzyme,
                    "section": title,
                    "statement": statement,
                }
            )

    return interactions


def _build_individual_interactions(
    table_rows,
):
    """
    Convert explicit CYP450 table entries into individual
    interaction records.

    Each record preserves:
    - interacting drug
    - enzyme
    - interaction type
    - DailyMed source
    - DailyMed section provenance

    No severity or clinical magnitude is inferred.
    """

    interactions = []

    for row in table_rows:

        enzyme = row.get(
            "enzyme"
        )

        for drug in row.get(
            "inhibitors",
            [],
        ):

            interactions.append(
                {
                    "interacting_drug": drug,
                    "interaction_type": "inhibitor",
                    "enzyme": enzyme,
                }
            )

        for drug in row.get(
            "inducers",
            [],
        ):

            interactions.append(
                {
                    "interacting_drug": drug,
                    "interaction_type": "inducer",
                    "enzyme": enzyme,
                }
            )

    return interactions


def extract_dailymed_ddi_evidence(
    sections,
    raw_xml=None,
):
    """
    Extract DailyMed Drug-Drug Interaction evidence.

    Returns:
    - section-level regulatory evidence
    - structured CYP450 table evidence
    - individual explicit interaction evidence
    - narrative CYP inhibitor evidence

    No unsupported interaction is inferred.
    """

    result = {
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "status": "no_evidence",
        "section_count": 0,
        "sections": [],
        "cyp450_interactions": [],
        "individual_interactions": [],
    }

    section_records = (
        _extract_section_records(
            sections
        )
    )

    for record in section_records:

        evidence = create_evidence(
            value=record["text"],
            unit=None,
            source=SOURCE,
            source_priority=SOURCE_PRIORITY,
            evidence_type=EVIDENCE_TYPE,
            evidence={
                "section": record["title"],
                "source": SOURCE,
            },
        )

        result["sections"].append(
            evidence
        )

    table_rows = []

    if raw_xml:

        table_rows = (
            _extract_cyp450_table_from_xml(
                raw_xml
            )
        )

        for row in table_rows:

            evidence = create_evidence(
                value=row["enzyme"],
                unit=None,
                source=SOURCE,
                source_priority=SOURCE_PRIORITY,
                evidence_type=EVIDENCE_TYPE,
                evidence={
                    "section":
                        "7.2 CYP450 Interactions",
                    "source": SOURCE,
                    "enzyme":
                        row["enzyme"],
                    "inhibitors":
                        row["inhibitors"],
                    "inducers":
                        row["inducers"],
                },
            )

            result["cyp450_interactions"].append(
                evidence
            )

    # -------------------------------------------------------------
    # Structured CYP450 table interactions
    # -------------------------------------------------------------

    individual_records = (
        _build_individual_interactions(
            table_rows
        )
    )

    # -------------------------------------------------------------
    # Narrative CYP inhibitor interactions
    # -------------------------------------------------------------

    narrative_records = (
        _build_narrative_cyp_interactions(
            section_records
        )
    )

    individual_records.extend(
        narrative_records
    )

    for record in individual_records:

        evidence_data = {
            "section": record.get(
                "section",
                "7.2 CYP450 Interactions",
            ),
            "source": SOURCE,
            "interacting_drug":
                record["interacting_drug"],
            "interaction_type":
                record["interaction_type"],
            "enzyme":
                record["enzyme"],
        }

        if record.get(
            "statement"
        ):
            evidence_data[
                "statement"
            ] = record[
                "statement"
            ]

        evidence = create_evidence(
            value=record[
                "interacting_drug"
            ],
            unit=None,
            source=SOURCE,
            source_priority=SOURCE_PRIORITY,
            evidence_type=EVIDENCE_TYPE,
            evidence=evidence_data,
        )

        result[
            "individual_interactions"
        ].append(
            evidence
        )

    result["section_count"] = len(
        result["sections"]
    )

    if (
        result["section_count"] > 0
        or result[
            "cyp450_interactions"
        ]
        or result[
            "individual_interactions"
        ]
    ):
        result["status"] = "success"

    return result


__all__ = [
    "SOURCE",
    "SOURCE_PRIORITY",
    "EVIDENCE_TYPE",
    "extract_dailymed_ddi_evidence",
]