import re

from engine.adme_evidence import create_evidence


def _clean_text(value):
    if value is None:
        return ""

    if isinstance(value, list):
        value = " ".join(
            str(item)
            for item in value
            if item is not None
        )

    return " ".join(
        str(value).split()
    ).strip()


def _split_sentences(text):
    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]


def _get_label_generic_names(raw_record):
    """
    Get generic ingredient names from the raw openFDA label identity.

    Current extractor scope requires exactly one generic name.
    Combination-product decomposition is intentionally not performed.
    """

    openfda = raw_record.get(
        "openfda"
    )

    if not isinstance(openfda, dict):
        return []

    generic_names = openfda.get(
        "generic_name",
        []
    )

    if isinstance(generic_names, str):
        generic_names = [
            generic_names
        ]

    if not isinstance(generic_names, list):
        return []

    cleaned = []

    for name in generic_names:

        name = _clean_text(name)

        if name:
            cleaned.append(name)

    return cleaned


def _extract_explicit_cyp_inhibitor_evidence(
    text,
    generic_name
):
    """
    Extract explicit CYP inhibitor evidence for the
    medicine represented by the FDA label.

    Supported enzyme forms:

        CYP2C9 / 2C9
        CYP2C19 / 2C19
        CYP3A4 / 3A4

    No inference is made from:

        - exposure changes
        - substrate relationships
        - unrelated uses of "inhibitor"
        - CYP mentions without explicit medicine inhibition
    """

    text = _clean_text(text)

    if not text:
        return []

    generic_name = _clean_text(
        generic_name
    )

    if not generic_name:
        return []

    sentences = _split_sentences(
        text
    )

    evidence_records = []

    enzyme_patterns = {
        "CYP2C9": r"(?:\bCYP2C9\b|\b2C9\b)",
        "CYP2C19": r"(?:\bCYP2C19\b|\b2C19\b)",
        "CYP3A4": r"(?:\bCYP3A4\b|\b3A4\b)"
    }

    # Escape the canonical label identity so that
    # names containing regex characters remain literal.
    drug_pattern = re.escape(
        generic_name
    )

    for sentence in sentences:

        if not re.search(
            rf"\b{drug_pattern}\b",
            sentence,
            flags=re.IGNORECASE
        ):
            continue

        if "inhibitor" not in sentence.lower():
            continue

        # ---------------------------------------------------------
        # Pattern 1:
        #
        # medicine ... inhibitor of CYP...
        #
        # Example:
        # fluconazole (inhibitor of CYP2C9, 2C19, and 3A4)
        # ---------------------------------------------------------

        direct_inhibitor_of = re.search(
            rf"{drug_pattern}\s*"
            r"(?:\([^)]*)?"
            r"\binhibitor\s+of\b"
            r"[^.]*",
            sentence,
            flags=re.IGNORECASE
        )

        # ---------------------------------------------------------
        # Pattern 2:
        #
        # medicine is a ... CYP... inhibitor
        #
        # Example:
        # Fluconazole is a moderate CYP2C9 and CYP3A4 inhibitor.
        # ---------------------------------------------------------

        medicine_is_inhibitor = re.search(
            rf"{drug_pattern}\s+"
            r"(?:is|was)\s+"
            r"(?:a|an)\s+"
            r"[^.]*?"
            r"\binhibitor\b",
            sentence,
            flags=re.IGNORECASE
        )

        # ---------------------------------------------------------
        # Pattern 3:
        #
        # medicine (strong inhibitor of CYP2C19;
        # moderate inhibitor of CYP2C9 and CYP3A4)
        # ---------------------------------------------------------

        medicine_parenthetical = re.search(
            rf"{drug_pattern}\s*\(([^)]*"
            r"\binhibitor\b[^)]*)\)",
            sentence,
            flags=re.IGNORECASE
        )

        matched_statement = (
            direct_inhibitor_of
            or medicine_is_inhibitor
            or medicine_parenthetical
        )

        if not matched_statement:
            continue

        for enzyme, pattern in enzyme_patterns.items():

            if not re.search(
                pattern,
                sentence,
                flags=re.IGNORECASE
            ):
                continue

            evidence_records.append(
                create_evidence(
                    value=generic_name,
                    unit=None,
                    source="openFDA",
                    source_priority=2,
                    evidence_type="regulatory_label",
                    evidence={
                        "section": "drug_interactions",
                        "source": "openFDA",
                        "interacting_drug": generic_name,
                        "interaction_type": "inhibitor",
                        "enzyme": enzyme,
                        "statement": sentence
                    }
                )
            )

    unique_records = []
    seen = set()

    for record in evidence_records:

        evidence = record.evidence or {}

        key = (
            evidence.get("interacting_drug"),
            evidence.get("interaction_type"),
            evidence.get("enzyme"),
            evidence.get("statement")
        )

        if key in seen:
            continue

        seen.add(key)
        unique_records.append(
            record
        )

    return unique_records


def extract_openfda_ddi_evidence(raw_record):
    """
    Extract conservative CYP inhibitor DDI evidence
    from an openFDA raw label.

    Current scope:

        - Single-ingredient FDA labels
        - Explicit CYP inhibitor statements
        - CYP2C9 / CYP2C19 / CYP3A4
        - FDA full-name and shorthand enzyme forms

    Does not perform:

        - combination-product decomposition
        - exposure-based mechanism inference
        - substrate-based mechanism inference
        - drug-pair mechanism inference
        - undocumented CYP relationships
    """

    if not isinstance(raw_record, dict):

        return {
            "source": "openFDA",
            "source_priority": 2,
            "evidence_type": "regulatory_label",
            "status": "error",
            "message": "raw_record must be a dictionary.",
            "individual_interactions": []
        }

    generic_names = _get_label_generic_names(
        raw_record
    )

    if not generic_names:

        return {
            "source": "openFDA",
            "source_priority": 2,
            "evidence_type": "regulatory_label",
            "status": "identity_unavailable",
            "message": (
                "FDA generic_name identity is unavailable."
            ),
            "individual_interactions": []
        }

    if len(generic_names) != 1:

        return {
            "source": "openFDA",
            "source_priority": 2,
            "evidence_type": "regulatory_label",
            "status": "combination_not_supported",
            "message": (
                "Multiple generic names were found; "
                "combination-product decomposition is "
                "not performed."
            ),
            "generic_names": generic_names,
            "individual_interactions": []
        }

    generic_name = generic_names[0]

    drug_interactions = raw_record.get(
        "drug_interactions"
    )

    if not drug_interactions:

        return {
            "source": "openFDA",
            "source_priority": 2,
            "evidence_type": "regulatory_label",
            "status": "no_evidence",
            "generic_name": generic_name,
            "individual_interactions": []
        }

    text = _clean_text(
        drug_interactions
    )

    evidence_records = (
        _extract_explicit_cyp_inhibitor_evidence(
            text,
            generic_name
        )
    )

    return {
        "source": "openFDA",
        "source_priority": 2,
        "evidence_type": "regulatory_label",
        "status": (
            "success"
            if evidence_records
            else "no_matching_evidence"
        ),
        "generic_name": generic_name,
        "individual_interactions": evidence_records
    }


__all__ = [
    "extract_openfda_ddi_evidence"
]