"""
DailyMed -> ADME evidence mapper.

Converts the frozen DailyMed ADME structure into ADMEEvidence
objects for field-level aggregation and correlation.

DailyMed is treated as a regulatory-label source and therefore
uses the highest current ADME source priority.

The mapper does not invent values. Missing fields remain absent.
"""

from engine.adme_evidence import create_evidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 1
EVIDENCE_TYPE = "regulatory_label"


def _make(value, unit=None, evidence=None):
    """
    Create ADMEEvidence for a non-empty value.

    Empty lists and None values are ignored.
    """

    if value is None:
        return None

    if isinstance(value, list) and not value:
        return None

    if value == "":
        return None

    return create_evidence(
        value=value,
        unit=unit,
        source=SOURCE,
        source_priority=SOURCE_PRIORITY,
        evidence_type=EVIDENCE_TYPE,
        evidence=evidence or "DailyMed Pharmacokinetics section",
    )


def map_dailymed_to_evidence(
    dailymed_adme,
    sections=None,
):
    """
    Convert mapped DailyMed ADME information into
    ADMEEvidence objects.

    Parameters
    ----------
    dailymed_adme : dict
        Output from map_dailymed_to_adme().

    sections : list, optional
        Original extracted DailyMed sections. Retained for
        compatibility and future section-specific provenance.

    Returns
    -------
    dict
        Field-keyed ADMEEvidence dictionary.
    """

    if not isinstance(dailymed_adme, dict):
        return {}

    evidence = {}

    evidence_text = "DailyMed Pharmacokinetics section"

    # =========================================================
    # ABSORPTION
    # =========================================================

    absorption = dailymed_adme.get(
        "absorption",
        {}
    )

    if not isinstance(absorption, dict):
        absorption = {}

    evidence["absorption.bioavailability"] = _make(
        absorption.get("bioavailability"),
        None,
        evidence_text,
    )

    evidence["absorption.tmax"] = _make(
        absorption.get("tmax"),
        None,
        evidence_text,
    )

    evidence["absorption.cmax"] = _make(
        absorption.get("cmax"),
        None,
        evidence_text,
    )

    evidence["absorption.food_effect"] = _make(
        absorption.get("food_effect"),
        None,
        evidence_text,
    )

    evidence["absorption.absorption_rate_mechanism"] = _make(
        absorption.get("absorption_rate_mechanism"),
        None,
        evidence_text,
    )

    # =========================================================
    # DISTRIBUTION
    # =========================================================

    distribution = dailymed_adme.get(
        "distribution",
        {}
    )

    if not isinstance(distribution, dict):
        distribution = {}

    evidence["distribution.plasma_protein_binding"] = _make(
        distribution.get("plasma_protein_binding"),
        None,
        evidence_text,
    )

    evidence["distribution.volume_of_distribution"] = _make(
        distribution.get("volume_of_distribution"),
        None,
        evidence_text,
    )

    evidence["distribution.tissue_distribution"] = _make(
        distribution.get("tissue_distribution"),
        None,
        evidence_text,
    )

    evidence["distribution.bbb_penetration"] = _make(
        distribution.get("bbb_penetration"),
        None,
        evidence_text,
    )

    evidence["distribution.other_distribution_information"] = _make(
        distribution.get("other_distribution_information"),
        None,
        evidence_text,
    )

    # =========================================================
    # METABOLISM
    # =========================================================

    metabolism = dailymed_adme.get(
        "metabolism",
        {}
    )

    if not isinstance(metabolism, dict):
        metabolism = {}

    evidence["metabolism.metabolic_pathways"] = _make(
        metabolism.get("metabolic_pathways"),
        None,
        evidence_text,
    )

    evidence["metabolism.metabolizing_enzymes"] = _make(
        metabolism.get("metabolizing_enzymes"),
        None,
        evidence_text,
    )

    evidence["metabolism.active_metabolites"] = _make(
        metabolism.get("active_metabolites"),
        None,
        evidence_text,
    )

    evidence["metabolism.inactive_metabolites"] = _make(
        metabolism.get("inactive_metabolites"),
        None,
        evidence_text,
    )

    evidence[
        "metabolism.drug_drug_metabolism_interactions"
    ] = _make(
        metabolism.get(
            "drug_drug_metabolism_interactions"
        ),
        None,
        evidence_text,
    )

    # =========================================================
    # ELIMINATION
    # =========================================================

    elimination = dailymed_adme.get(
        "elimination",
        {}
    )

    if not isinstance(elimination, dict):
        elimination = {}

    evidence["elimination.half_life"] = _make(
        elimination.get("half_life"),
        None,
        evidence_text,
    )

    evidence["elimination.clearance"] = _make(
        elimination.get("clearance"),
        None,
        evidence_text,
    )

    evidence["elimination.renal_excretion"] = _make(
        elimination.get("renal_excretion"),
        None,
        evidence_text,
    )

    evidence["elimination.fecal_biliary_excretion"] = _make(
        elimination.get("fecal_biliary_excretion"),
        None,
        evidence_text,
    )

    evidence["elimination.percent_excreted_unchanged"] = _make(
        elimination.get("percent_excreted_unchanged"),
        None,
        evidence_text,
    )

    evidence["elimination.route_of_elimination"] = _make(
        elimination.get("route_of_elimination"),
        None,
        evidence_text,
    )

    # Remove empty entries.
    return {
        field: value
        for field, value in evidence.items()
        if value is not None
    }