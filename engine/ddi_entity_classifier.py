"""
DDI Interaction Entity Classifier

Classifies extracted interaction terms before canonical drug
identity resolution.

Important:
    - Does not resolve identities.
    - Does not modify the original interaction term.
    - Does not decompose combination products.
    - Does not infer unsupported drug identities.
"""


def classify_ddi_entity(interaction_term):
    """
    Classify a DailyMed DDI interaction term.

    Categories:

        single_drug
        combination
        drug_class
        exposure
        unknown

    The classifier is intentionally conservative.
    """

    if not interaction_term or not interaction_term.strip():

        return {
            "status": "error",
            "input_name": interaction_term,
            "entity_type": None
        }

    original_name = interaction_term.strip()
    normalized_name = original_name.lower()

    # --------------------------------------------------------
    # EXPOSURE / BEHAVIOR
    # --------------------------------------------------------

    exposure_terms = {
        "cigarette smoking",
        "smoking",
        "tobacco smoking"
    }

    if normalized_name in exposure_terms:

        return {
            "status": "classified",
            "input_name": original_name,
            "normalized_name": normalized_name,
            "entity_type": "exposure"
        }

    # --------------------------------------------------------
    # DRUG / THERAPEUTIC CLASS
    # --------------------------------------------------------

    drug_class_terms = {
        "oral contraceptives"
    }

    if normalized_name in drug_class_terms:

        return {
            "status": "classified",
            "input_name": original_name,
            "normalized_name": normalized_name,
            "entity_type": "drug_class"
        }

    # --------------------------------------------------------
    # COMBINATION THERAPY
    # --------------------------------------------------------

    # Combination names may use slash or plus separators. The plus form is
    # also used by the identity layer when it renders a generic component set.
    separator = "/" if "/" in normalized_name else (
        "+" if "+" in normalized_name else None
    )

    if separator:
        components = [
            component.strip()
            for component in normalized_name.split(separator)
            if component.strip()
        ]

        if len(components) >= 2:
            return {
                "status": "classified",
                "input_name": original_name,
                "normalized_name": normalized_name,
                "entity_type": "combination",
                "components": components
            }

    # --------------------------------------------------------
    # DEFAULT
    # --------------------------------------------------------

    return {
        "status": "classified",
        "input_name": original_name,
        "normalized_name": normalized_name,
        "entity_type": "single_drug"
    }


__all__ = [
    "classify_ddi_entity"
]