"""
PubChem Mechanism of Action evidence extraction.

Extracts only explicit Mechanism of Action evidence from
PubChem PUG-View records.

Design principles:
- Preserve every explicit MoA statement.
- Never infer mechanisms.
- Never convert biochemical reactions into MoA.
- Preserve PubChem reference/provenance metadata.
- Ignore navigation-only entries.
- Keep this module completely separate from frozen ADME logic.
"""

from engine.adme_evidence import create_evidence


SOURCE = "PubChem"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "curated"


def _get_pharmacology_section(record):
    """
    Locate the PubChem 'Pharmacology and Biochemistry' section.
    """

    if not isinstance(record, dict):
        return None

    sections = record.get("Section", [])

    if not isinstance(sections, list):
        return None

    for section in sections:

        if not isinstance(section, dict):
            continue

        if section.get("TOCHeading") == "Pharmacology and Biochemistry":
            return section

    return None


def _get_mechanism_of_action_section(record):
    """
    Locate the explicit PubChem Mechanism of Action section.
    """

    pharmacology = _get_pharmacology_section(record)

    if not pharmacology:
        return None

    sections = pharmacology.get("Section", [])

    if not isinstance(sections, list):
        return None

    for section in sections:

        if not isinstance(section, dict):
            continue

        if section.get("TOCHeading") == "Mechanism of Action":
            return section

    return None


def _extract_text_from_value(value):
    """
    Extract textual content from a PubChem PUG-View Value object.

    Supports the common StringWithMarkup representation.
    """

    if not isinstance(value, dict):
        return None

    strings = value.get("StringWithMarkup")

    if not isinstance(strings, list):
        return None

    texts = []

    for item in strings:

        if isinstance(item, dict):

            text = item.get("String")

            if text:
                texts.append(str(text).strip())

        elif isinstance(item, str):

            text = item.strip()

            if text:
                texts.append(text)

    if not texts:
        return None

    return " ".join(texts).strip()


def _is_navigation_entry(value):
    """
    Identify PubChem entries that point to a complete record or
    external navigation target rather than providing mechanism text.
    """

    if not isinstance(value, dict):
        return False

    if value.get("ExternalTableName"):
        return True

    if value.get("URL"):
        return True

    if value.get("StringWithMarkup"):

        strings = value.get("StringWithMarkup")

        if isinstance(strings, list):

            combined = " ".join(
                str(item.get("String", ""))
                for item in strings
                if isinstance(item, dict)
            ).lower()

            if "complete" in combined and (
                "mechanism of action" in combined
            ):
                return True

    return False


def _build_provenance(information):
    """
    Preserve PubChem reference metadata without altering it.
    """

    if not isinstance(information, dict):
        return {}

    provenance = {}

    if information.get("ReferenceNumber") is not None:
        provenance["reference_number"] = (
            information.get("ReferenceNumber")
        )

    if information.get("Description") is not None:
        provenance["reference_description"] = (
            information.get("Description")
        )

    if information.get("Reference") is not None:
        provenance["reference"] = (
            information.get("Reference")
        )

    if information.get("ExtendedReference") is not None:
        provenance["extended_reference"] = (
            information.get("ExtendedReference")
        )

    return provenance


def extract_pubchem_moa_evidence(record):
    """
    Extract explicit PubChem Mechanism of Action evidence.

    Parameters
    ----------
    record : dict
        Raw PubChem PUG-View record.

    Returns
    -------
    dict
        Stable MoA evidence result.
    """

    result = {
        "status": "no_evidence",
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "mechanism_count": 0,
        "mechanisms": [],
    }

    moa_section = _get_mechanism_of_action_section(record)

    if not moa_section:
        return result

    information = moa_section.get("Information", [])

    if not isinstance(information, list):
        return result

    for item in information:

        if not isinstance(item, dict):
            continue

        value = item.get("Value")

        if _is_navigation_entry(value):
            continue

        text = _extract_text_from_value(value)

        if not text:
            continue

        provenance = _build_provenance(item)

        evidence_record = create_evidence(
            value=text,
            unit=None,
            source=SOURCE,
            source_priority=SOURCE_PRIORITY,
            evidence_type=EVIDENCE_TYPE,
            evidence={
                "section": "Mechanism of Action",
                **provenance,
            },
        )

        result["mechanisms"].append(
            evidence_record
        )

    if result["mechanisms"]:

        result["mechanism_count"] = len(
            result["mechanisms"]
        )

        result["status"] = "success"

    return result


def extract_pubchem_moa_from_wrapper(pubchem_result):
    """
    Extract MoA evidence from the wrapper returned by
    get_pug_view_record_by_cid().
    """

    if not isinstance(pubchem_result, dict):
        return {
            "status": "no_evidence",
            "source": SOURCE,
            "source_priority": SOURCE_PRIORITY,
            "evidence_type": EVIDENCE_TYPE,
            "mechanism_count": 0,
            "mechanisms": [],
        }

    record = pubchem_result.get("record")

    if not isinstance(record, dict):
        return {
            "status": "no_evidence",
            "source": SOURCE,
            "source_priority": SOURCE_PRIORITY,
            "evidence_type": EVIDENCE_TYPE,
            "mechanism_count": 0,
            "mechanisms": [],
        }

    return extract_pubchem_moa_evidence(record)


__all__ = [
    "SOURCE",
    "SOURCE_PRIORITY",
    "EVIDENCE_TYPE",
    "extract_pubchem_moa_evidence",
    "extract_pubchem_moa_from_wrapper",
]