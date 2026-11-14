"""
DailyMed Pharmacodynamics Extraction

Extracts explicit pharmacodynamic and mechanism-of-action evidence
from DailyMed Clinical Pharmacology sections.

This module is intentionally separate from the frozen ADME/PK path.

Evidence rules:
- Extract only text explicitly present in DailyMed.
- Preserve the wording of the source.
- Do not infer mechanisms.
- Do not convert pharmacodynamic observations into unsupported
  molecular mechanisms.
- Support embedded subsections such as:
    12.1 Mechanism of Action
    12.2 Pharmacodynamics
    12.3 Pharmacokinetics
- Return no_evidence when the required subsection is absent.
"""

import re


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "regulatory_label"


def _clean_text(value):
    """Normalize text without changing its substantive meaning."""
    if value is None:
        return ""

    text = str(value)

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n+", "\n", text)

    return text.strip()


def _find_clinical_pharmacology_text(sections):
    """
    Locate a DailyMed Clinical Pharmacology section.
    """

    if not sections:
        return None

    for section in sections:
        title = _clean_text(section.get("title"))
        text = _clean_text(section.get("text"))

        if not title or not text:
            continue

        if "clinical pharmacology" in title.lower():
            return text

    return None


def _extract_subsection(text, subsection_number, next_numbers):
    """
    Extract the body of an explicitly numbered subsection.

    Example:

        12.2 Pharmacodynamics <content>
        12.3 Pharmacokinetics <content>

    Returns only <content>, excluding the subsection heading.
    """

    if not text:
        return None

    text = _clean_text(text)

    next_pattern = "|".join(
        re.escape(number)
        for number in next_numbers
    )

    pattern = (
        rf"\b{re.escape(subsection_number)}\s+"
        rf"(?:Mechanism\s+of\s+Action|Pharmacodynamics)\s+"
        rf"(?P<body>.*?)"
        rf"(?=\b(?:{next_pattern})\b|$)"
    )

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if not match:
        return None

    body = _clean_text(match.group("body"))

    if not body:
        return None

    return body


def _extract_mechanism_of_action(text):
    """
    Extract explicit 12.1 Mechanism of Action evidence.
    """

    return _extract_subsection(
        text,
        "12.1",
        ["12.2", "12.3"],
    )


def _extract_pharmacodynamics(text):
    """
    Extract explicit 12.2 Pharmacodynamics evidence.
    """

    if not text:
        return None

    text = _clean_text(text)

    pattern = (
        r"\b12\.2\s+Pharmacodynamics\s+"
        r"(?P<body>.*?)"
        r"(?=\b12\.3\b|$)"
    )

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if not match:
        return None

    body = _clean_text(match.group("body"))

    if not body:
        return None

    return body


def get_pharmacodynamics_from_sections(sections):
    """
    Extract explicit DailyMed mechanism-of-action and
    pharmacodynamic evidence.

    Parameters
    ----------
    sections : list
        Output sections from DailyMed retrieval.

    Returns
    -------
    dict
        Stable DailyMed PD evidence structure.
    """

    result = {
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "status": "no_evidence",
        "clinical_pharmacology_source_found": False,
        "mechanism_of_action": None,
        "pharmacodynamics": None,
    }

    clinical_pharmacology_text = (
        _find_clinical_pharmacology_text(sections)
    )

    if not clinical_pharmacology_text:
        return result

    result["clinical_pharmacology_source_found"] = True

    mechanism_of_action = _extract_mechanism_of_action(
        clinical_pharmacology_text
    )

    pharmacodynamics = _extract_pharmacodynamics(
        clinical_pharmacology_text
    )

    if mechanism_of_action:
        result["mechanism_of_action"] = mechanism_of_action

    if pharmacodynamics:
        result["pharmacodynamics"] = pharmacodynamics

    if mechanism_of_action or pharmacodynamics:
        result["status"] = "success"

    return result