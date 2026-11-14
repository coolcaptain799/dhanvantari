"""
DDI Combination Resolver

Resolves the individual components of a combination interaction
term while preserving the original combination name.

Important:
    - The original interaction term is never replaced.
    - Each component is resolved independently.
    - No component identity is inferred.
    - Existing ddi_identity.py remains unchanged.
"""

from engine.ddi_identity import resolve_ddi_identity


def resolve_ddi_combination(
    interaction_term,
    components
):
    """
    Resolve each component of a combination interaction.

    Parameters
    ----------
    interaction_term : str
        Original interaction term extracted from DailyMed.

    components : list
        Components identified by ddi_entity_classifier.

    Returns
    -------
    dict
        Combination identity record.
    """

    if not interaction_term or not interaction_term.strip():

        return {
            "status": "error",
            "input_name": interaction_term,
            "entity_type": "combination",
            "components": []
        }

    if not components:

        return {
            "status": "error",
            "input_name": interaction_term,
            "entity_type": "combination",
            "components": [],
            "message": "Combination components cannot be empty."
        }

    resolved_components = []

    for component in components:
        try:
            identity = resolve_ddi_identity(component)
        except Exception:
            # A failed component lookup must remain unresolved and must never
            # be promoted into a resolved combination identity.
            identity = {
                "status": "unresolved",
                "ddi_identity_eligible": False,
                "message": "Component identity lookup failed; provider diagnostics were withheld.",
            }

        if not isinstance(identity, dict):
            identity = {
                "status": "unresolved",
                "ddi_identity_eligible": False,
                "message": "Component identity lookup returned an invalid response.",
            }

        resolved_components.append({
            "input_name": component,
            "identity": identity
        })

    resolved_count = sum(
        1
        for component in resolved_components
        if (
            component["identity"].get("status") == "resolved"
            and component["identity"].get("ddi_identity_eligible") is True
        )
    )

    total_count = len(resolved_components)

    if resolved_count == total_count:
        status = "resolved"
    elif resolved_count > 0:
        status = "partially_resolved"
    else:
        status = "unresolved"

    return {
        "status": status,
        "input_name": interaction_term,
        "entity_type": "combination",
        "components": resolved_components,
        "resolved_components": resolved_count,
        "total_components": total_count
    }


__all__ = [
    "resolve_ddi_combination"
]