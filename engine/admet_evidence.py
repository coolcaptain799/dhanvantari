"""Evidence-preserving mapping of existing PK and toxicology records into ADMET.

This module does not generate predictions or clinical hazard conclusions. It
organizes already-retrieved source records under the ADMET domain contract.
"""
from __future__ import annotations

from copy import deepcopy
import re


_PK_DOMAIN_FIELDS = {
    "absorption": ("bioavailability", "tmax", "cmax", "food_effect", "absorption_rate_mechanism", "rate_of_absorption", "extent_of_absorption"),
    "distribution": ("plasma_protein_binding", "volume_of_distribution", "tissue_distribution", "bbb_penetration"),
    "metabolism": ("metabolic_pathways", "metabolizing_enzymes", "metabolites"),
    "excretion": ("half_life", "clearance", "renal_excretion", "fecal_excretion", "fraction_excreted_unchanged", "route_of_elimination"),
}


def _append_unique(target, value):
    if not isinstance(target, list) or value is None:
        return
    candidate = deepcopy(value)
    if candidate not in target:
        target.append(candidate)


def _toxicity_targets(annotation):
    domains = annotation.get("domain") if isinstance(annotation, dict) else []
    if isinstance(domains, str):
        domains = [domains]
    domains = set(domains or [])
    text = str(annotation.get("text") or "").lower()
    targets = []
    mapping = {
        "carcinogenicity": "carcinogenicity",
        "genotoxicity": "genotoxicity",
        "reproductive_developmental_toxicity": "reproductive_developmental_toxicity",
    }
    for source_domain, target_field in mapping.items():
        if source_domain in domains:
            targets.append(target_field)
    organ_patterns = (
        (r"\bhepatotoxic", "hepatotoxicity"),
        (r"\bnephrotoxic", "nephrotoxicity"),
        (r"\bcardiotoxic", "cardiotoxicity"),
        (r"\bneurotoxic", "neurotoxicity"),
    )
    if "organ_toxicity" in domains:
        matched = [field for pattern, field in organ_patterns if re.search(pattern, text)]
        targets.extend(matched or ["other_toxicity"])
    if domains.intersection({"general_toxicity", "acute_toxicity"}):
        targets.append("other_toxicity")
    return list(dict.fromkeys(targets))


def populate_admet_evidence(record, toxicology_result=None):
    """Populate ADMET evidence containers from existing profile evidence.

    Returns a count summary. The ADMET prediction status intentionally remains
    not_assessed: source text or PK evidence is not a computational prediction.
    """
    admet = getattr(record, "admet", None)
    pharmacology = getattr(record, "pharmacology", None)
    physchem = getattr(record, "physicochemical_properties", None)
    if not isinstance(admet, dict) or not isinstance(pharmacology, dict):
        return {"status": "invalid_record", "mapped_evidence_count": 0}

    pk = pharmacology.get("pharmacokinetics")
    if not isinstance(pk, dict):
        pk = {}
    evidence_by_field = pk.get("evidence")
    if not isinstance(evidence_by_field, dict):
        evidence_by_field = {}

    mapped = 0
    for domain, fields in _PK_DOMAIN_FIELDS.items():
        target_domain = admet.setdefault(domain, {})
        target_evidence = target_domain.setdefault("evidence", [])
        for field in fields:
            values = evidence_by_field.get(field, [])
            values = values if isinstance(values, list) else [values]
            for item in values:
                if not isinstance(item, dict):
                    continue
                enriched = {**deepcopy(item), "admet_domain": domain, "pk_field": field}
                before = len(target_evidence)
                _append_unique(target_evidence, enriched)
                mapped += len(target_evidence) - before

    # Permeability remains a structure/assay-derived endpoint, not inferred
    # from bioavailability or absorption narrative.
    if isinstance(physchem, dict):
        permeability = physchem.get("permeability")
        permeability = permeability if isinstance(permeability, list) else ([permeability] if permeability else [])
        target_permeability = admet.setdefault("absorption", {}).setdefault("permeability", [])
        for item in permeability:
            before = len(target_permeability)
            _append_unique(target_permeability, item)
            mapped += len(target_permeability) - before

    metabolism = pk.get("metabolism") if isinstance(pk.get("metabolism"), dict) else {}
    target_metabolism = admet.setdefault("metabolism", {})
    for source_key, target_key in (("metabolites", "metabolites"), ("metabolizing_enzymes", "enzymes"), ("metabolic_pathways", "metabolic_pathways")):
        values = metabolism.get(source_key)
        values = values if isinstance(values, list) else ([values] if values else [])
        evidence_values = evidence_by_field.get(source_key, [])
        evidence_values = evidence_values if isinstance(evidence_values, list) else [evidence_values]
        values = list(values) + [
            item.get("value") for item in evidence_values
            if isinstance(item, dict) and item.get("value") is not None
        ]
        destination = target_metabolism.setdefault(target_key, [])
        for item in values:
            before = len(destination)
            _append_unique(destination, item)
            mapped += len(destination) - before

    excretion = pk.get("excretion") if isinstance(pk.get("excretion"), dict) else {}
    routes = excretion.get("route_of_elimination")
    routes = routes if isinstance(routes, list) else ([routes] if routes else [])
    target_routes = admet.setdefault("excretion", {}).setdefault("routes", [])
    for item in routes:
        before = len(target_routes)
        _append_unique(target_routes, item)
        mapped += len(target_routes) - before

    toxicity = admet.setdefault("toxicity", {})
    toxicity_fields = (
        "hepatotoxicity", "nephrotoxicity", "cardiotoxicity", "neurotoxicity",
        "genotoxicity", "carcinogenicity",
        "reproductive_developmental_toxicity", "other_toxicity",
    )
    for field in toxicity_fields:
        toxicity.setdefault(field, [])
    toxicity.setdefault("evidence", [])

    annotations = toxicology_result.get("annotations", []) if isinstance(toxicology_result, dict) else []
    for annotation in annotations:
        if not isinstance(annotation, dict) or not annotation.get("text"):
            continue
        for target_field in _toxicity_targets(annotation):
            before = len(toxicity[target_field])
            _append_unique(toxicity[target_field], annotation)
            mapped += len(toxicity[target_field]) - before
        before = len(toxicity["evidence"])
        _append_unique(toxicity["evidence"], annotation)
        mapped += len(toxicity["evidence"]) - before

    if annotations:
        toxicity["data_status"] = "source_evidence_available"
    elif toxicity.get("data_status") == "source_evidence_available" and not toxicity["evidence"]:
        toxicity["data_status"] = "not_assessed"

    # Do not change prediction_status: evidence retrieval is not prediction.
    admet.setdefault("prediction_status", "not_assessed")
    admet["evidence_coverage"] = {
        "summary_type": "source_evidence_mapping_only",
        "mapped_evidence_count": mapped,
        "toxicity_annotation_count": len(annotations),
        "prediction_status": admet.get("prediction_status", "not_assessed"),
    }
    return {
        "status": "available" if mapped else "no_evidence",
        "mapped_evidence_count": mapped,
        "toxicity_annotation_count": len(annotations),
        "prediction_status": admet.get("prediction_status", "not_assessed"),
    }
