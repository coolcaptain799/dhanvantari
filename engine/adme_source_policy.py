"""
Field-specific source policy for ADME evidence.

This module determines how suitable a source is for a particular
ADME field.

Important:
- This is NOT a global source ranking.
- Different sources may be preferred for different fields.
- Missing evidence is not treated as contradictory evidence.
- The policy does not retrieve, transform, or invent evidence.
"""

# Lower number = stronger preference for that field.
#
# These policies are intentionally conservative and are based only
# on source capabilities currently implemented and verified in the
# project.

FIELD_SOURCE_PRIORITY = {

    # =========================================================
    # ABSORPTION
    # =========================================================

    "absorption.bioavailability": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "absorption.tmax": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "absorption.cmax": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "absorption.food_effect": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "absorption.absorption_rate_mechanism": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    # =========================================================
    # DISTRIBUTION
    # =========================================================

    "distribution.plasma_protein_binding": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "distribution.volume_of_distribution": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "distribution.tissue_distribution": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "distribution.bbb_penetration": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "distribution.other_distribution_information": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    # =========================================================
    # METABOLISM
    # =========================================================

    "metabolism.metabolic_pathways": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "metabolism.metabolizing_enzymes": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "metabolism.active_metabolites": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "metabolism.inactive_metabolites": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "metabolism.drug_drug_metabolism_interactions": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    # =========================================================
    # ELIMINATION
    # =========================================================

    "elimination.half_life": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "elimination.clearance": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "elimination.renal_excretion": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "elimination.fecal_biliary_excretion": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "elimination.percent_excreted_unchanged": {
        "DailyMed": 1,
        "PubChem": 1,
    },

    "elimination.route_of_elimination": {
        "DailyMed": 1,
        "PubChem": 1,
    },
}


def get_field_source_priority(field_name, source):
    """
    Return the source priority for a specific ADME field.

    Lower number means stronger preference.

    If the field/source combination has not been explicitly
    defined, return None rather than inventing a priority.
    """

    field_policy = FIELD_SOURCE_PRIORITY.get(field_name)

    if not field_policy:
        return None

    return field_policy.get(source)


def is_source_supported_for_field(field_name, source):
    """
    Check whether a source has an explicit policy for a field.
    """

    return get_field_source_priority(
        field_name,
        source,
    ) is not None