"""
Medication Name and Identifier Classifier

Purpose:
- Classify names and identifiers returned by external sources.
- Keep identifiers separate from actual medication names.
- Provide a common classification vocabulary for the identity layer.

This is a first-stage rule-based classifier.
Source-specific information should be preferred when available.
"""

import re


CLASSIFICATIONS = [
    "canonical",
    "synonym",
    "chemical_name",
    "brand_name",
    "cas_identifier",
    "chemical_identifier",
    "product_name",
    "unknown"
]


def is_cas_identifier(value):
    """
    Check whether a value has the standard CAS Registry Number format.

    Example:
    50-78-2
    """

    if not value:
        return False

    value = str(value).strip()

    pattern = r"^\d{2,7}-\d{2}-\d$"

    return bool(re.match(pattern, value))


def is_chemical_identifier(value):
    """
    Detect some common chemical identifier patterns.

    This is intentionally conservative.
    """

    if not value:
        return False

    value = str(value).strip()

    # InChI
    if value.startswith("InChI="):
        return True

    # InChIKey
    if re.match(
        r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$",
        value
    ):
        return True

    return False


def classify_pubchem_item(
    value,
    position=0
):
    """
    Classify a PubChem synonym-list item.

    Important:
    PubChem's synonym list can contain many different
    kinds of identifiers and names.

    Without additional source metadata, classification
    remains conservative.
    """

    if not value:
        return "unknown"

    value = str(value).strip()

    if not value:
        return "unknown"

    # CAS Registry Number
    if is_cas_identifier(value):
        return "cas_identifier"

    # InChI / InChIKey
    if is_chemical_identifier(value):
        return "chemical_identifier"

    # The first PubChem synonym is often the queried/
    # preferred compound name, but we do not automatically
    # call it canonical for the whole system.
    if position == 0:
        return "synonym"

    # Conservative default.
    return "synonym"


def classify_name(
    value,
    source=None,
    relationship=None,
    position=0
):
    """
    General name/identifier classifier.

    Source-specific information and explicit relationships
    take priority over generic pattern matching.
    """

    if not value:
        return "unknown"

    value = str(value).strip()

    if not value:
        return "unknown"

    # Explicit relationship supplied by an authoritative source.
    if relationship in CLASSIFICATIONS:
        return relationship

    # General identifier detection.
    if is_cas_identifier(value):
        return "cas_identifier"

    if is_chemical_identifier(value):
        return "chemical_identifier"

    # PubChem-specific classification.
    if source == "PubChem":
        return classify_pubchem_item(
            value,
            position
        )

    # Generic source fallback.
    return "unknown"


def classify_items(
    items,
    source=None
):
    """
    Classify a list of values.

    Returns structured records containing:
    - value
    - source
    - type
    - position
    """

    classified = []

    for position, item in enumerate(items):

        item_type = classify_name(
            item,
            source=source,
            position=position
        )

        classified.append({
            "value": item,
            "source": source,
            "type": item_type,
            "position": position
        })

    return classified


def is_supported_classification(value):
    """
    Check whether a classification belongs to our
    controlled vocabulary.
    """

    return value in CLASSIFICATIONS