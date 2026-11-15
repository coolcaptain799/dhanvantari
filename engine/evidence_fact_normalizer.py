
"""
Conservative scientific fact normalization for Dhanvantari.

Creates traceable derived facts without mutating source evidence or inferring
structured mechanisms from narrative text.

ADME normalization uses the original structural evidence path. This prevents
endpoint assignment based on narrative keyword guessing.
"""
from copy import deepcopy


def _get(value, key, default=None):
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def _metadata(item):
    value = _get(item, "evidence")
    return value if isinstance(value, dict) else {}


def _clean(value):
    if value is None:
        return None
    text = " ".join(str(value).strip().split())
    return text or None


def _source_reference(item, metadata):
    keys = (
        "set_id",
        "setid",
        "spl_version",
        "effective_date",
        "document_id",
        "source_table",
        "source_section",
        "source_row_index",
        "section",
        "source_description",
        "references",
    )

    reference = {
        key: deepcopy(metadata[key])
        for key in keys
        if metadata.get(key) is not None
        and str(metadata[key]).strip()
    }
    if "setid" in reference and "set_id" not in reference:
        reference["set_id"] = reference.pop("setid")
    return reference


# Explicit mappings based on verified pharmacokinetics evidence paths.
_ADME_PATHS = {
    "absorption.bioavailability": ("absorption", "bioavailability"),
    "absorption.tmax": ("absorption", "tmax"),
    "absorption.food_effect": ("absorption", "food_effect"),
    "distribution.plasma_protein_binding": (
        "distribution", "plasma_protein_binding"
    ),
    "distribution.volume_of_distribution": (
        "distribution", "volume_of_distribution"
    ),
    "metabolism.metabolizing_enzymes": (
        "metabolism", "metabolizing_enzymes"
    ),
    "elimination.clearance": ("elimination", "clearance"),
    "elimination.renal_excretion": ("elimination", "renal_excretion"),
    "elimination.percent_excreted_unchanged": (
        "elimination", "percent_excreted_unchanged"
    ),
    "elimination.route_of_elimination": (
        "elimination", "route_of_elimination"
    ),
}


def _adme_field_from_path(structural_path):
    if not isinstance(structural_path, (list, tuple)):
        return None

    for part in structural_path:
        field = str(part).strip()
        if field in _ADME_PATHS:
            return field

    return None


def _is_unavailable(value):
    """Identify explicit absence statements, not clinical measurements."""
    values = value if isinstance(value, (list, tuple)) else [value]

    unavailable_phrases = (
        "there is no information available",
        "no information available",
        "information is not available",
        "data are not available",
        "not available",
        "not reported",
    )

    usable_values = [
        _clean(item)
        for item in values
        if _clean(item) is not None
    ]

    if not usable_values:
        return True

    # A mixed collection containing at least one usable observation
    # must not be collapsed into an unavailable fact. Treat the collection
    # as unavailable only when every supplied value is an absence statement.
    return all(
        any(phrase in item.casefold() for phrase in unavailable_phrases)
        for item in usable_values
    )


def _normalization_context(section, metadata):
    return {
        "section": _clean(
            metadata.get("source_section") or section
        ),
        "population": _clean(metadata.get("population")),
        "route": _clean(metadata.get("route")),
        "formulation": _clean(metadata.get("formulation")),
        "dose": _clean(metadata.get("dose")),
        "time_context": _clean(metadata.get("time_context")),
        "study_context": _clean(metadata.get("study_context")),
    }


def normalize_evidence_record(
    item,
    subject=None,
    structural_path=None,
):
    source = _clean(_get(item, "source"))
    value = _get(item, "value")
    metadata = _metadata(item)
    section = _clean(metadata.get("section"))

    common = {
        "source": source,
        "source_priority": _get(item, "source_priority"),
        "evidence_type": _get(item, "evidence_type"),
        "source_reference": _source_reference(item, metadata),
        "original_value": deepcopy(value),
        "original_unit": deepcopy(_get(item, "unit")),
        "original_evidence": deepcopy(_get(item, "evidence")),
    }

    # ADME normalization uses structural identity, never narrative guessing.
    adme_field = _adme_field_from_path(structural_path)

    if adme_field is not None:
        adme_domain, endpoint = _ADME_PATHS[adme_field]

        path_value = (
            list(structural_path)
            if isinstance(structural_path, (list, tuple))
            else None
        )

        adme_common = {
            **common,
            "domain": "pharmacokinetics",
            "adme_domain": adme_domain,
            "adme_endpoint": endpoint,
            "structural_path": path_value,
            "subject": _clean(subject),
            "predicate": endpoint,
            "object": deepcopy(value),
            "unit": deepcopy(_get(item, "unit")),
            "context": _normalization_context(section, metadata),
        }

        if _is_unavailable(value):
            return {
                **adme_common,
                "normalization_status": "unavailable_review_required",
                "fact_id": None,
                "object": None,
                "normalization_note": (
                    "The source explicitly reports unavailable information "
                    "or provides no usable value. Retained as evidence, not "
                    "normalized as a clinical measurement."
                ),
            }

        return {
            **adme_common,
            "normalization_status": "normalized_structured",
            "fact_id": f"adme:{adme_domain}:{endpoint}",
            "normalization_note": (
                "ADME endpoint assigned from the original structural "
                "evidence path. Original source value and provenance "
                "are retained without narrative inference."
            ),
        }

    # Reciprocal clinical PK interaction: index medicine (perpetrator)
    # measured against exposure of a concomitant medicine (affected drug).
    # Direction is retained as a point-estimate descriptor; it is NOT a
    # significance claim because the confidence interval may include 1.
    perpetrator = _clean(metadata.get("perpetrator_drug"))
    affected_drug = _clean(metadata.get("affected_drug"))
    endpoint = _clean(metadata.get("endpoint"))
    analyte = _clean(metadata.get("analyte"))
    interaction_category = _clean(metadata.get("interaction_category"))
    allowed_endpoints = {"cmax", "aucinf", "cmax,u", "aucinf,u", "auclast"}

    if (
        perpetrator
        and affected_drug
        and endpoint
        and endpoint.casefold() in allowed_endpoints
        and value is not None
        and _clean(_get(item, "unit"))
    ):
        def _slug(text):
            return "_".join(
                "".join(
                    ch.lower() if ch.isalnum() else " "
                    for ch in text
                ).split()
            )

        fact_id = (
            "ddi_pk_exposure_ratio:"
            + _slug(perpetrator) + ":"
            + _slug(affected_drug) + ":"
            + _slug(endpoint) + ":"
            + (_slug(analyte) if analyte else "unspecified")
        )
        return {
            **common,
            "normalization_status": "normalized_structured",
            "fact_id": fact_id,
            "domain": "drug_drug_interactions",
            "subject": perpetrator,
            "predicate": "measured_exposure_ratio",
            "object": affected_drug,
            "perpetrator_drug": perpetrator,
            "affected_drug": affected_drug,
            "endpoint": endpoint,
            "analyte": analyte,
            "analyte_scope": _clean(metadata.get("analyte_scope")),
            "interaction_category": interaction_category,
            "direction": _clean(metadata.get("direction")),
            "confidence_interval": deepcopy(
                metadata.get("confidence_interval")
            ),
            "context": {
                "section": _clean(
                    metadata.get("source_section") or section
                ),
                "population": None,
                "route": None,
                "formulation": None,
                "dose": _clean(
                    metadata.get("concomitant_drug_regimen")
                ),
                "time_context": None,
                "study_context": _clean(
                    metadata.get("source_drug_descriptor")
                ),
            },
            "normalization_note": (
                "Measured exposure ratio retained as a structured PK "
                "interaction. Direction describes the point estimate only; "
                "interpret the confidence interval before drawing a "
                "clinical conclusion."
            ),
        }

    interacting_drug = _clean(metadata.get("interacting_drug"))
    interaction_type = _clean(metadata.get("interaction_type"))
    enzyme = _clean(metadata.get("enzyme"))

    if interacting_drug and interaction_type and enzyme:
        relation = interaction_type.lower().replace(" ", "_")
        return {
            **common,
            "normalization_status": "normalized_structured",
            "fact_id": (
                f"ddi_enzyme_interaction:{relation}:{enzyme.lower()}"
            ),
            "domain": "drug_drug_interactions",
            "subject": _clean(subject),
            "predicate": relation,
            "object": enzyme,
            "interacting_drug": interacting_drug,
            "context": {
                "section": section,
                "population": None,
                "route": None,
                "formulation": None,
                "dose": None,
                "time_context": None,
                "study_context": None,
            },
        }

    category = _clean(metadata.get("interaction_category"))

    if category and metadata.get("evidence_scope") == "class_level":
        return {
            **common,
            "normalization_status": "normalized_class_level",
            "fact_id": "ddi_class_interaction:" + category.lower(),
            "domain": "drug_drug_interactions",
            "subject": _clean(subject),
            "predicate": "class_level_interaction",
            "object": category,
            "interacting_drug": None,
            "clinical_impact": _clean(metadata.get("clinical_impact")),
            "intervention": _clean(metadata.get("intervention")),
            "context": {
                "section": section,
                "population": None,
                "route": None,
                "formulation": None,
                "dose": None,
                "time_context": None,
                "study_context": None,
            },
        }

    # ChEMBL structured target/action metadata: explicit target and action.
    action_type = _clean(metadata.get("action_type"))
    target_name = _clean(metadata.get("target_name"))
    target_id = _clean(metadata.get("target_chembl_id"))
    target_type = _clean(metadata.get("target_type"))

    if action_type and target_name and target_id:
        action = action_type.lower().replace(" ", "_")
        return {
            **common,
            "normalization_status": "normalized_structured",
            "fact_id": f"moa_target_action:{action}:{target_id.lower()}",
            "domain": "mechanism_of_action",
            "subject": _clean(subject),
            "predicate": action,
            "object": target_name,
            "target_id": target_id,
            "target_type": target_type,
            "interacting_drug": None,
            "context": {
                "section": section,
                "population": None,
                "route": None,
                "formulation": None,
                "dose": None,
                "time_context": None,
                "study_context": None,
            },
        }

    if section and (
        "mechanism of action" in section.lower()
        or section.strip().startswith("12.1")
    ):
        return {
            **common,
            "normalization_status": "narrative_only_review_required",
            "fact_id": None,
            "domain": "mechanism_of_action",
            "subject": _clean(subject),
            "predicate": None,
            "object": None,
            "context": {"section": section},
            "normalization_note": (
                "Narrative mechanism retained verbatim; target and "
                "relationship were not inferred."
            ),
        }

    return {
        **common,
        "normalization_status": "unclassified_review_required",
        "fact_id": None,
        "domain": None,
        "subject": _clean(subject),
        "predicate": None,
        "object": None,
        "context": {"section": section},
        "normalization_note": (
            "No supported structured normalization rule matched."
        ),
    }


def normalize_evidence_records(records, subject=None):
    if not isinstance(records, (list, tuple)):
        return []

    normalized = []

    for entry in records:
        structural_path = None
        item = entry

        # Backward-compatible support for path-aware collector output:
        # (evidence_record, structural_path).
        if (
            isinstance(entry, tuple)
            and len(entry) == 2
            and isinstance(entry[1], (tuple, list))
        ):
            item, structural_path = entry

        normalized.append(
            normalize_evidence_record(
                item,
                subject=subject,
                structural_path=structural_path,
            )
        )

    return normalized


__all__ = [
    "normalize_evidence_record",
    "normalize_evidence_records",
]
