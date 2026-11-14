import re


def _clean_text(text):
    """
    Normalize whitespace while preserving the original meaning.
    """

    if not text:
        return ""

    text = str(text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def _sentence_list(text):
    """
    Split text into individual sentences.
    """

    if not text:
        return []

    text = _clean_text(text)

    # Protect decimal numbers such as 1.8 or 2.0
    text = re.sub(
        r"(?<=\d)\.(?=\d)",
        "<DECIMAL>",
        text,
    )

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text,
    )

    output = []

    for sentence in sentences:

        sentence = sentence.replace(
            "<DECIMAL>",
            ".",
        )

        sentence = sentence.strip()

        if sentence:
            output.append(sentence)

    return output


def _get_section_text(sections, title):
    """
    Retrieve the text of one DailyMed section by title.
    """

    if not isinstance(sections, list):
        return ""

    target = title.strip().lower()

    for section in sections:

        if not isinstance(section, dict):
            continue

        section_title = _clean_text(
            section.get("title", "")
        ).lower()

        if section_title == target:
            return _clean_text(
                section.get("text", "")
            )

    return ""


def _is_metabolism_interaction(sentence):
    """
    Determine whether a drug-interaction statement is explicitly
    related to drug metabolism or metabolic enzymes.

    Renal clearance, pharmacodynamic interactions, protein-binding
    interactions, and other non-metabolic interactions are excluded.
    """

    lower = sentence.lower()

    interaction_terms = (
        "interaction",
        "coadministration",
        "concomitant",
        "co-administration",
        "coadministration",
    )

    metabolism_terms = (
        "metabol",
        "cyp",
        "cytochrome p450",
        "enzyme induction",
        "enzyme inhibition",
        "inhibitor of",
        "inducer of",
        "metabolic pathway",
    )

    has_interaction = any(
        term in lower
        for term in interaction_terms
    )

    has_metabolism = any(
        term in lower
        for term in metabolism_terms
    )

    return has_interaction and has_metabolism


def extract_dailymed_metabolism_interactions(sections):
    """
    Extract only drug-drug interactions that are explicitly
    related to metabolism or metabolic enzymes.

    Other DailyMed drug interactions are deliberately excluded.
    """

    text = _get_section_text(
        sections,
        "Drug Interactions",
    )

    if not text:
        return []

    sentences = _sentence_list(text)

    interactions = []

    for sentence in sentences:

        if _is_metabolism_interaction(sentence):
            interactions.append(sentence)

    return interactions


def extract_dailymed_interaction_evidence(sections):
    """
    Return structured DailyMed interaction evidence.

    The output is intentionally conservative.
    """

    metabolism_interactions = (
        extract_dailymed_metabolism_interactions(
            sections
        )
    )

    return {
        "drug_drug_metabolism_interactions":
            metabolism_interactions,
    }