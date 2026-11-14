"""
ADME schema for the Medication Understanding & Visual Learning Platform.

This file defines the fixed ADME structure.
Source-specific retrieval logic must NOT be placed here.
"""

ADME_SCHEMA = {
    "absorption": {
        "bioavailability": None,
        "tmax": None,
        "cmax": None,
        "food_effect": None,
        "absorption_rate_mechanism": None,
    },

    "distribution": {
        "plasma_protein_binding": None,
        "volume_of_distribution": None,
        "tissue_distribution": None,
        "bbb_penetration": None,
        "other_distribution_information": None,
    },

    "metabolism": {
        "metabolic_pathways": [],
        "metabolizing_enzymes": [],
        "active_metabolites": [],
        "inactive_metabolites": [],
        "drug_drug_metabolism_interactions": [],
    },

    "elimination": {
        "half_life": None,
        "clearance": None,
        "renal_excretion": None,
        "fecal_biliary_excretion": None,
        "percent_excreted_unchanged": None,
        "route_of_elimination": None,
    },
}


# Source priority is fixed for the entire project.
SOURCE_PRIORITY = {
    "DailyMed": 1,
    "PubChem": 2,
    "Other validated sources": 3,
}

def get_empty_adme():
    """
    Return a fresh empty ADME structure.

    A new structure is created each time so that data from
    one drug cannot accidentally leak into another drug.
    """

    return {
        "absorption": {
            "bioavailability": None,
            "tmax": None,
            "cmax": None,
            "food_effect": None,
            "absorption_rate_mechanism": None,
        },

        "distribution": {
            "plasma_protein_binding": None,
            "volume_of_distribution": None,
            "tissue_distribution": None,
            "bbb_penetration": None,
            "other_distribution_information": None,
        },

        "metabolism": {
            "metabolic_pathways": [],
            "metabolizing_enzymes": [],
            "active_metabolites": [],
            "inactive_metabolites": [],
            "drug_drug_metabolism_interactions": [],
        },

        "elimination": {
            "half_life": None,
            "clearance": None,
            "renal_excretion": None,
            "fecal_biliary_excretion": None,
            "percent_excreted_unchanged": None,
            "route_of_elimination": None,
        },
    }


def get_source_priority(source):
    """
    Return the numerical priority of a source.
    Lower number = higher priority.
    """

    return SOURCE_PRIORITY.get(
        source,
        SOURCE_PRIORITY["Other validated sources"]
    )