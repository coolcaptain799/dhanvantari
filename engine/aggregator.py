import re
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from APIs.provider_errors import classify_provider_exception
from database.drug_record import DrugRecord

from engine.identity_resolver import (
    resolve_medication_identity
)

from engine.moa_aggregator import (
    build_chembl_pharmacodynamics,
    build_moa_record,
)

from engine.dailymed_pharmacodynamics import (
    get_pharmacodynamics_from_sections
)

from engine.dailymed_selector import (
    get_retrievable_sections
)

from engine.pharmacokinetics import (
    extract_adme_from_sections
)

from engine.dailymed_mapper import (
    map_dailymed_to_adme,
    map_dailymed_to_evidence,
)

from engine.pubchem import (
    extract_pubchem_adme,
    extract_pubchem_physicochemical_annotations,
    extract_pubchem_toxicology_annotations,
)

from engine.pubchem_mapper import (
    map_pubchem_to_adme,
)

from engine.pubchem_evidence import (
    map_pubchem_to_evidence,
)
from engine.dailymed_ddi import (
    extract_dailymed_ddi_evidence
)
from engine.dailymed_clinical_ddi_pk import (
    extract_dailymed_reciprocal_pk_evidence
)

from engine.evidence_engine import (
    build_evidence_report
)

from engine.clinical_safety_intelligence import (
    build_clinical_safety_intelligence,
)
from engine.clinical_dosing_intelligence import (
    build_clinical_dosing_intelligence,
)

from APIs.pubchem import (
    get_pubchem_record,
    get_pug_view_record_by_cid,
)

from APIs.who import (
    get_who_reference,
    get_who_record_by_atc
)

from APIs.rxclass import (
    get_atc_classes_by_rxcui
)

from APIs.chembl import (
    get_chembl_record
)

from engine.logd_engine import (
    attach_logd_observations,
)

from engine.logd_interpretation import (
    interpret_logd_observations,
)

from APIs.openfda import (
    get_fda_label_by_generic_name
)

from engine.source_integration import build_source_integration_report


def _safe_call(function, *args, **kwargs):
    """Run an optional source operation without exposing exception details.

    Provider adapters normally return their own sanitized payloads. This
    fallback protects the aggregation boundary when an adapter, mapper, or
    internal extraction helper raises before returning one.
    """
    try:
        return function(*args, **kwargs)
    except Exception as exc:
        return classify_provider_exception("Dhanvantari source operation", exc)


def _timed_safe_call(record, source_name, function, *args, **kwargs):
    """Run one source operation and record elapsed wall-clock time."""
    started = perf_counter()
    result = _safe_call(function, *args, **kwargs)
    elapsed = perf_counter() - started

    performance = record.evidence.setdefault("performance", {})
    timings = performance.setdefault("source_timings", {})
    timings[source_name] = {
        "duration_seconds": round(elapsed, 4),
        "status": (
            result.get("status")
            if isinstance(result, dict)
            else "unknown"
        ),
    }
    return result


def _parallel_safe_calls(record, operations):
    """Run independent provider retrievals concurrently and record timings.

    Worker threads only retrieve source payloads. All DrugRecord mutation and
    evidence merging remains on the calling thread, preserving deterministic
    merge order and avoiding shared-record races.
    """
    if not isinstance(operations, dict) or not operations:
        return {}

    def execute(function, args, kwargs):
        started = perf_counter()
        result = _safe_call(function, *args, **kwargs)
        return result, perf_counter() - started

    results = {}
    timings = {}
    with ThreadPoolExecutor(
        max_workers=min(4, len(operations)),
        thread_name_prefix="dhanvantari-source",
    ) as executor:
        futures = {
            name: executor.submit(function_wrapper, function, args, kwargs)
            for name, (function_wrapper, function, args, kwargs) in (
                (name, (execute, *operation))
                for name, operation in operations.items()
            )
        }
        # Resolve in declared operation order so output and timing metadata
        # remain stable regardless of provider completion order.
        for name, future in futures.items():
            result, elapsed = future.result()
            results[name] = result
            timings[name] = {
                "duration_seconds": round(elapsed, 4),
                "status": result.get("status") if isinstance(result, dict) else "unknown",
            }

    performance = record.evidence.setdefault("performance", {})
    source_timings = performance.setdefault("source_timings", {})
    source_timings.update(timings)
    return results


def _merge_pharmacodynamics_source(record, source_name, source_result):
    """Store one PD source without replacing evidence from another source."""
    pd_record = record.pharmacology.get("pharmacodynamics")
    if not isinstance(pd_record, dict):
        pd_record = {}
        record.pharmacology["pharmacodynamics"] = pd_record

    pd_record[source_name] = source_result

    coverage = pd_record.setdefault("data_coverage", {})
    if not isinstance(coverage, dict):
        coverage = {}
        pd_record["data_coverage"] = coverage

    if source_name == "chembl" and isinstance(source_result, dict):
        pd_record["bioactivity_records"] = source_result.get("bioactivity_records", [])
        pd_record["quantitative_activities"] = source_result.get("quantitative_activities", [])
        pd_record["quantitative_activity_count"] = source_result.get("quantitative_activity_count", 0)
        if source_result.get("status") == "success":
            coverage["mechanism_evidence"] = (
                "available" if source_result.get("mechanisms") else "no_evidence"
            )
            coverage["quantitative_activity_evidence"] = (
                "available" if source_result.get("quantitative_activities") else "no_evidence"
            )

    if source_name == "dailymed" and isinstance(source_result, dict):
        has_dailymed_pd = bool(source_result.get("pharmacodynamics"))
        coverage["clinical_pd_narrative"] = (
            "available" if has_dailymed_pd else "no_evidence"
        )
        if source_result.get("mechanism_of_action"):
            coverage["mechanism_evidence"] = "available"

    has_evidence = False
    chembl = pd_record.get("chembl")
    if isinstance(chembl, dict):
        has_evidence = bool(
            chembl.get("mechanisms") or chembl.get("quantitative_activities")
        )
    dailymed = pd_record.get("dailymed")
    if isinstance(dailymed, dict):
        has_evidence = has_evidence or bool(
            dailymed.get("mechanism_of_action") or dailymed.get("pharmacodynamics")
        )

    # Keep evidence existence separate from retrieval completeness. A source
    # error must never be converted into "no_evidence" merely because another
    # source returned an empty successful response.
    assessment_sources = [
        value for value in (chembl, dailymed) if isinstance(value, dict)
    ]
    source_statuses = [
        str(value.get("status") or "unknown").strip().lower()
        for value in assessment_sources
    ]
    successful_assessments = sum(
        status in {"success", "no_evidence", "not_found"}
        for status in source_statuses
    )
    failed_assessments = sum(
        status in {"error", "source_error", "retrieval_error", "timeout"}
        for status in source_statuses
    )

    pd_record["source_assessment"] = {
        "assessed_source_count": len(assessment_sources),
        "successful_source_count": successful_assessments,
        "failed_source_count": failed_assessments,
        "source_statuses": {
            name: (
                value.get("status") or "unknown"
            )
            for name, value in (
                ("chembl", chembl), ("dailymed", dailymed)
            )
            if isinstance(value, dict)
        },
    }

    if has_evidence:
        pd_record["status"] = "available"
        pd_record["retrieval_status"] = (
            "partial" if failed_assessments else "complete"
        )
    elif failed_assessments:
        pd_record["status"] = "retrieval_incomplete"
        pd_record["retrieval_status"] = "partial"
    elif successful_assessments == len(assessment_sources) and len(assessment_sources) == 2:
        pd_record["status"] = "no_evidence"
        pd_record["retrieval_status"] = "complete"
    elif successful_assessments:
        pd_record["status"] = "partially_assessed"
        pd_record["retrieval_status"] = "partial"
    else:
        pd_record["status"] = "not_assessed"
        pd_record["retrieval_status"] = "not_assessed"

    return pd_record


def _add_source(record, source_name, result):

    source_entry = {
        "source": source_name,
        "status": (
            result.get("status")
            if isinstance(result, dict)
            else "unknown"
        )
    }

    if isinstance(result, dict):

        # Preserve stable provider error taxonomy and retry guidance. These
        # fields are already sanitized by provider adapters / _safe_call.
        if result.get("error"):
            source_entry["error"] = result.get("error")
        if isinstance(result.get("retryable"), bool):
            source_entry["retryable"] = result.get("retryable")

        if result.get("source_url"):

            source_entry["source_url"] = result.get(
                "source_url"
            )

        if result.get("message"):

            source_entry["message"] = result.get(
                "message"
            )

        # Coverage is distinct from source retrieval status. In particular,
        # a valid DailyMed label may contain no PK section at all.
        for key in (
            "pk_coverage_status",
            "candidate_search_complete",
            "selected_pk_signal",
            "candidate_count",
            "single_ingredient_count",
            "retrieved_candidate_count",
        ):
            if key in result:
                source_entry[key] = result[key]

    record.evidence["sources"].append(
        source_entry
    )


def _store_adme_evidence(
    pharmacokinetics,
    evidence_by_field
):
    """
    Store source-specific ADME evidence without
    overwriting evidence from other sources.
    """

    if not isinstance(
        pharmacokinetics,
        dict
    ):
        return

    if not isinstance(
        evidence_by_field,
        dict
    ):
        return

    existing_evidence = pharmacokinetics.get(
        "evidence"
    )

    if not isinstance(
        existing_evidence,
        dict
    ):
        existing_evidence = {}

        pharmacokinetics[
            "evidence"
        ] = existing_evidence

    for field_name, evidence_items in evidence_by_field.items():

        if not isinstance(
            field_name,
            str
        ):
            continue

        if evidence_items is None:
            continue

        if not isinstance(
            evidence_items,
            list
        ):
            evidence_items = [evidence_items]

        field_records = existing_evidence.get(
            field_name
        )

        if not isinstance(
            field_records,
            list
        ):
            field_records = []

            existing_evidence[
                field_name
            ] = field_records

        for item in evidence_items:

            if hasattr(item, "to_dict") and callable(item.to_dict):

                evidence_record = item.to_dict()

            elif isinstance(item, dict):

                evidence_record = item.copy()

            else:

                continue

            if not all(
                evidence_record.get(key)
                for key in [
                    "source",
                    "evidence_type"
                ]
            ):
                continue

            if "value" not in evidence_record:
                continue

            if evidence_record not in field_records:

                field_records.append(
                    evidence_record
                )



def _merge_pubchem_adme_into_pk(
    pharmacokinetics,
    mapped_adme
):
    """
    Merge normalized PubChem ADME values into the DrugRecord PK schema.

    Existing values (including DailyMed values) are preserved.
    Source-specific evidence is stored separately by _store_adme_evidence.
    """

    if not isinstance(pharmacokinetics, dict):
        return

    if not isinstance(mapped_adme, dict):
        return

    def set_if_missing(section, field, value):
        if value is None:
            return

        if isinstance(value, str) and not value.strip():
            return

        current = section.get(field)

        if current is None or current == []:
            section[field] = value

    def append_information(section, value, label=None):
        if value is None:
            return

        values = value if isinstance(value, list) else [value]

        information = section.setdefault("other_information", [])

        if not isinstance(information, list):
            return

        for item in values:
            if item is None:
                continue

            if isinstance(item, str) and not item.strip():
                continue

            entry = f"{label}: {item}" if label else item

            if entry not in information:
                information.append(entry)

    def merge_list(section, field, value):
        if value is None:
            return

        values = value if isinstance(value, list) else [value]
        current = section.setdefault(field, [])

        if not isinstance(current, list):
            return

        for item in values:
            if item is not None and item not in current:
                current.append(item)

    # ABSORPTION
    source = mapped_adme.get("absorption", {})
    target = pharmacokinetics.setdefault("absorption", {})

    if isinstance(source, dict) and isinstance(target, dict):
        set_if_missing(
            target,
            "bioavailability",
            source.get("bioavailability")
        )
        set_if_missing(
            target,
            "tmax",
            source.get("tmax")
        )
        set_if_missing(
            target,
            "time_to_peak_concentration",
            source.get("tmax")
        )
        merge_list(
            target,
            "food_effect",
            source.get("food_effect")
        )
        append_information(
            target,
            source.get("cmax"),
            "Cmax"
        )
        append_information(
            target,
            source.get("absorption_rate_mechanism"),
            "Absorption mechanism"
        )

    # DISTRIBUTION
    source = mapped_adme.get("distribution", {})
    target = pharmacokinetics.setdefault("distribution", {})

    if isinstance(source, dict) and isinstance(target, dict):
        for field in (
            "plasma_protein_binding",
            "volume_of_distribution",
            "tissue_distribution"
        ):
            set_if_missing(target, field, source.get(field))

        append_information(
            target,
            source.get("bbb_penetration"),
            "BBB penetration"
        )
        append_information(
            target,
            source.get("other_distribution_information")
        )

    # METABOLISM
    source = mapped_adme.get("metabolism", {})
    target = pharmacokinetics.setdefault("metabolism", {})

    if isinstance(source, dict) and isinstance(target, dict):
        merge_list(
            target,
            "metabolic_pathways",
            source.get("metabolic_pathways")
        )
        merge_list(
            target,
            "metabolizing_enzymes",
            source.get("metabolizing_enzymes")
        )

        metabolites = []
        for field in ("active_metabolites", "inactive_metabolites"):
            value = source.get(field)
            if value:
                metabolites.extend(
                    value if isinstance(value, list) else [value]
                )

        merge_list(target, "metabolites", metabolites)

        append_information(
            target,
            source.get("drug_drug_metabolism_interactions"),
            "Drug interaction metabolism information"
        )
        append_information(
            target,
            source.get("metabolism_evidence"),
            "Metabolism evidence"
        )

    # ELIMINATION maps to the DrugRecord's EXCRETION domain.
    source = mapped_adme.get(
        "elimination",
        mapped_adme.get("excretion", {})
    )
    target = pharmacokinetics.setdefault("excretion", {})

    if isinstance(source, dict) and isinstance(target, dict):
        set_if_missing(
            target,
            "renal_excretion",
            source.get("renal_excretion")
        )
        set_if_missing(
            target,
            "fecal_excretion",
            source.get("fecal_biliary_excretion")
        )
        set_if_missing(
            target,
            "fraction_excreted_unchanged",
            source.get("percent_excreted_unchanged")
        )

        merge_list(
            target,
            "route_of_elimination",
            source.get("route_of_elimination")
        )

        set_if_missing(
            target,
            "half_life",
            source.get("half_life")
        )
        set_if_missing(
            target,
            "clearance",
            source.get("clearance")
        )
        append_information(
            target,
            source.get("half_life"),
            "Half-life"
        )
        append_information(
            target,
            source.get("clearance"),
            "Clearance"
        )


def _finalize_performance(record, lookup_started):
    """Store total lookup duration alongside individual source timings."""
    performance = record.evidence.setdefault("performance", {})
    performance["total_duration_seconds"] = round(
        perf_counter() - lookup_started, 4
    )


def _finalize_evidence_assessment(record):
    """
    Attach an evidence inventory to the medicine record.

    API retrieval success remains a retrieval metric; it is not converted
    into a clinical confidence label.
    """
    report = build_evidence_report(record)
    record.evidence["assessment"] = report
    record.evidence["confidence"] = "not_assigned"
    record.evidence["source_integration"] = build_source_integration_report(
        record.evidence.get("sources", [])
    )
    return report


def _first_value(value):

    if isinstance(value, list):

        if value:
            return value[0]

        return None

    return value


def _populate_identity(record, identity):

    if not isinstance(identity, dict):
        return

    if identity.get("status") != "success":
        return

    identity_type = identity.get("type")

    # Backward compatibility: older callers and deterministic tests may
    # provide a successful ingredient-only identity without an explicit
    # type. Infer ingredient scope only when no product identity is present.
    if identity_type is None:
        has_product_identity = bool(
            identity.get("product_rxnorm_id")
            or identity.get("product_name")
            or identity.get("strength")
            or identity.get("dosage_form")
            or identity.get("ingredients")
        )
        if identity.get("name") and not has_product_identity:
            identity_type = "ingredient"

    # Classify the resolved record without changing the resolver result.
    if identity_type == "ingredient":
        record.profile_type = "active_ingredient"
        resolution_scope = identity.get("resolution_scope") or "direct_ingredient"

    elif identity_type == "product_or_brand":
        record.profile_type = "product"
        resolution_scope = identity.get("resolution_scope")

        if not resolution_scope:
            resolution_scope = "multi_or_unresolved_ingredient_product"

    else:
        # Do not assign authoritative identity metadata for unknown types.
        return

    record.identity["identity_type"] = identity_type
    record.identity["resolution_scope"] = resolution_scope

    record.identity["generic_name"] = identity.get("name")
    record.identity["preferred_name"] = identity.get("name")
    record.identity["product_name"] = identity.get("product_name")
    record.identity["strength"] = identity.get("strength")
    record.identity["dosage_form"] = identity.get("dosage_form")
    record.identity["route"] = identity.get("route")

    # Retain the legacy field for existing consumers.
    record.identity["rxnorm_id"] = identity.get("rxnorm_id")

    # Store ingredient and product identifiers independently.
    ingredient_rxnorm_id = None

    if identity_type == "ingredient":
        ingredient_rxnorm_id = identity.get("rxnorm_id")

    elif (
        identity_type == "product_or_brand"
        and resolution_scope == "single_ingredient_product"
    ):
        ingredient_rxnorm_id = identity.get("rxnorm_id")

    record.identity["ingredient_rxnorm_id"] = ingredient_rxnorm_id
    record.identity["product_rxnorm_id"] = identity.get("product_rxnorm_id")

    ingredients = identity.get("ingredients")
    if isinstance(ingredients, list):
        record.identity["ingredients"] = ingredients

    brand_names = identity.get("brand_names")
    if isinstance(brand_names, list):
        record.identity["brand_names"] = brand_names

    synonyms = identity.get("synonyms")
    if isinstance(synonyms, list):
        record.identity["synonyms"] = synonyms



def _pubchem_identity_is_eligible(pubchem):
    """Return whether PubChem data may enter the trusted molecule profile.

    Explicit identity decisions are fail-closed: only a validated molecular
    name match is eligible. Older callers that predate identity_status remain
    supported when the field is entirely absent.
    """
    if not isinstance(pubchem, dict):
        return False

    if "identity_status" not in pubchem:
        return True  # Legacy response compatibility.

    return pubchem.get("identity_status") == "validated_name_match"


def _eligible_pubchem_cid(pubchem):
    """Return a CID only from a successful, identity-eligible PubChem response."""
    if not isinstance(pubchem, dict):
        return None

    if pubchem.get("status") not in {"success", "partial_success"}:
        return None

    if not _pubchem_identity_is_eligible(pubchem):
        return None

    cid = pubchem.get("cid")
    return cid if cid not in (None, "") else None


def _populate_pubchem(record, pubchem):

    if not isinstance(pubchem, dict):
        return

    if pubchem.get("status") not in {"success", "partial_success"}:
        return

    # Explicit identity decisions are fail-closed. Inconclusive, ambiguous,
    # unverified, and unknown statuses remain audit evidence only.
    if not _pubchem_identity_is_eligible(pubchem):
        return

    if not record.chemistry.get("chemical_name"):
        record.chemistry["chemical_name"] = pubchem.get("chemical_name")

    if not record.chemistry.get("isomeric_smiles"):
        record.chemistry["isomeric_smiles"] = pubchem.get("isomeric_smiles")

    structure = pubchem.get("structure")
    if isinstance(structure, dict):
        record.chemistry["structure_status"] = structure.get("status", "unknown")
        record.chemistry["structure_source"] = structure.get("source")
        record.chemistry["structure_format"] = structure.get("format")
        record.chemistry["structure_dimensionality"] = structure.get("dimensionality")
        if structure.get("status") == "success" and structure.get("record"):
            record.chemistry["chemical_structure"] = {
                "format": structure.get("format"),
                "dimensionality": structure.get("dimensionality"),
                "content_type": structure.get("content_type"),
                "source": structure.get("source"),
                "cid": structure.get("cid"),
                "record": structure.get("record"),
                "url": structure.get("url"),
                "fallback_used": structure.get("fallback_used", False),
            }

    if not record.chemistry.get(
        "molecular_formula"
    ):

        record.chemistry[
            "molecular_formula"
        ] = pubchem.get(
            "molecular_formula"
        )

    if not record.chemistry.get(
        "molecular_weight"
    ):

        record.chemistry[
            "molecular_weight"
        ] = pubchem.get(
            "molecular_weight"
        )

    if not record.chemistry.get(
        "smiles"
    ):

        record.chemistry[
            "smiles"
        ] = pubchem.get(
            "canonical_smiles"
        )

    if not record.chemistry.get(
        "inchi"
    ):

        record.chemistry[
            "inchi"
        ] = pubchem.get(
            "inchi"
        )

    if not record.chemistry.get(
        "inchikey"
    ):

        record.chemistry[
            "inchikey"
        ] = pubchem.get(
            "inchikey"
        )

    cid = pubchem.get("cid")

    if cid:

        record.chemistry[
            "other_identifiers"
        ]["pubchem_cid"] = cid




def _valid_pubchem_descriptor_value(field_name, value):
    """Accept only finite, scientifically plausible PubChem descriptors.

    Invalid values are ignored rather than coerced into scientific facts.
    LogP/XLogP may be negative; nonnegative molecular counts and TPSA
    must not be negative. Count descriptors must be whole numbers.
    """
    import math

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if not math.isfinite(float(value)):
        return False
    if field_name in {
        "topological_polar_surface_area",
        "hydrogen_bond_donors",
        "hydrogen_bond_acceptors",
        "rotatable_bond_count",
    } and value < 0:
        return False
    if field_name in {
        "hydrogen_bond_donors",
        "hydrogen_bond_acceptors",
        "rotatable_bond_count",
    } and not float(value).is_integer():
        return False
    return True

def _populate_pubchem_physicochemical(record, pubchem):
    """
    Map PubChem structure-derived descriptors into the dedicated
    DrugRecord physicochemical section while retaining provenance.

    PubChem XLogP is stored in the dedicated xlogp field. The legacy
    logp field is also populated when empty for backward compatibility.
    Existing values and their provenance are preserved. PubChem XLogP
    remains a computed descriptor, not an experimental LogP or LogD.
    """
    if not isinstance(pubchem, dict):
        return

    if pubchem.get("status") not in {"success", "partial_success"}:
        return

    # Explicit identity decisions are fail-closed. Inconclusive, ambiguous,
    # unverified, and unknown statuses remain audit evidence only.
    if not _pubchem_identity_is_eligible(pubchem):
        return

    properties = record.physicochemical_properties
    if not isinstance(properties, dict):
        return

    descriptor_fields = {
        "xlogp": ("xlogp", "XLogP", "logp"),
        "topological_polar_surface_area": (
            "topological_polar_surface_area", "TPSA"
        ),
        "hydrogen_bond_donors": (
            "hydrogen_bond_donor_count", "HBondDonorCount"
        ),
        "hydrogen_bond_acceptors": (
            "hydrogen_bond_acceptor_count", "HBondAcceptorCount"
        ),
        "rotatable_bond_count": (
            "rotatable_bond_count", "RotatableBondCount"
        ),
    }

    source_metadata = pubchem.get("descriptor_metadata")
    if not isinstance(source_metadata, dict):
        source_metadata = {}

    stored_metadata = properties.setdefault("descriptor_metadata", {})
    if not isinstance(stored_metadata, dict):
        stored_metadata = {}
        properties["descriptor_metadata"] = stored_metadata

    metadata_keys = {
        "xlogp": "xlogp",
        "topological_polar_surface_area": "topological_polar_surface_area",
        "hydrogen_bond_donors": "hydrogen_bond_donor_count",
        "hydrogen_bond_acceptors": "hydrogen_bond_acceptor_count",
        "rotatable_bond_count": "rotatable_bond_count",
    }

    source_field_labels = {
        "xlogp": "XLogP",
        "topological_polar_surface_area": "TPSA",
        "hydrogen_bond_donors": "HBondDonorCount",
        "hydrogen_bond_acceptors": "HBondAcceptorCount",
        "rotatable_bond_count": "RotatableBondCount",
    }

    available_count = 0

    for target_field, source_keys in descriptor_fields.items():
        value = None
        source_field = None

        for source_key in source_keys:
            candidate = pubchem.get(source_key)
            if candidate is not None:
                value = candidate
                source_field = source_key
                break

        if value is None:
            continue

        # Reject malformed or physically invalid descriptors rather than
        # coercing them into scientific profile values.
        if not _valid_pubchem_descriptor_value(target_field, value):
            continue

        # Keep the legacy H-bond fields and their explicit count aliases
        # synchronized when one side is missing. Prefer an already stored
        # alias over a newly retrieved value; never overwrite either field
        # when both already contain values, because a disagreement must
        # remain visible for later review rather than being silently fixed.
        alias_fields = {
            "hydrogen_bond_donors": "hydrogen_bond_donor_count",
            "hydrogen_bond_acceptors": "hydrogen_bond_acceptor_count",
        }
        alias_field = alias_fields.get(target_field)
        current_value = properties.get(target_field)
        if alias_field:
            alias_value = properties.get(alias_field)
            if (current_value is None or current_value == []) and (
                alias_value is not None and alias_value != []
            ):
                properties[target_field] = alias_value
                current_value = alias_value

        if current_value is None or current_value == []:
            properties[target_field] = value
            current_value = value

        if alias_field:
            alias_value = properties.get(alias_field)
            if alias_value is None or alias_value == []:
                properties[alias_field] = current_value

        if properties.get(target_field) is not None:
            available_count += 1

        metadata = source_metadata.get(metadata_keys[target_field])
        if not isinstance(metadata, dict):
            metadata = {
                "source": pubchem.get("source", "PubChem PUG REST"),
                "source_field": source_field_labels[target_field],
                "method_type": "not_specified",
            }

        metadata = dict(metadata)
        metadata.setdefault("source", pubchem.get("source", "PubChem PUG REST"))
        metadata.setdefault("source_field", source_field)
        stored_metadata.setdefault(target_field, metadata)

        # Provenance applies to both names for the same descriptor. Preserve
        # any metadata already attached to either alias independently.
        if alias_field:
            if alias_field not in stored_metadata:
                stored_metadata[alias_field] = dict(
                    stored_metadata.get(target_field, metadata)
                )
            if target_field not in stored_metadata and alias_field in stored_metadata:
                stored_metadata[target_field] = dict(stored_metadata[alias_field])

        # Backward compatibility: older Dhanvantari consumers and tests
        # use "logp". Mirror PubChem XLogP there only when that legacy
        # field is empty; never overwrite an existing LogP value or its
        # provenance. Keep the dedicated xlogp metadata independent.
        if target_field == "xlogp":
            legacy_logp = properties.get("logp")
            if legacy_logp is None or legacy_logp == []:
                properties["logp"] = value

                legacy_metadata = dict(metadata)
                stored_metadata.setdefault("logp", legacy_metadata)

    if available_count == len(descriptor_fields):
        properties["data_status"] = "available"
    elif available_count > 0 and properties.get("data_status") == "not_assessed":
        properties["data_status"] = "partially_assessed"


def _populate_pubchem_physical_annotations(record, annotations):
    """Retain PubChem physical/thermodynamic observations with provenance.

    Source text is deliberately not converted into numeric values here:
    units, temperature, pressure, solvent and measurement conditions must
    be interpreted before a normalized scalar can be asserted.
    """
    if not isinstance(annotations, dict):
        return
    items = annotations.get("physical_property_annotations")
    if not isinstance(items, list) or not items:
        return
    physical = getattr(record, "physical_properties", None)
    if not isinstance(physical, dict):
        return
    evidence = physical.setdefault("evidence", [])
    if not isinstance(evidence, list):
        return
    for item in items:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        category = item.get("property_category")
        if not isinstance(text, str) or not text.strip() or not category:
            continue
        observation = {
            "property_category": category,
            "original_text": text.strip(),
            "source": "PubChem PUG-View",
            "source_section_heading": item.get("source_section_heading"),
            "section_path": list(item.get("section_path") or []),
            "references": list(item.get("references") or []),
            "reference_records": list(item.get("reference_records") or []),
            "reference_numbers": list(item.get("reference_numbers") or []),
            "interpretation_status": "source_text_preserved_not_normalized",
        }
        if observation not in evidence:
            evidence.append(observation)
        physical["data_status"] = "partially_assessed"


def _populate_pubchem_pka_annotations(record, annotations):
    """
    Store explicitly reported PubChem PUG-View pKa observations.

    Numeric values are parsed only when the source text explicitly labels
    them as pKa assignments. Original annotation text, section hierarchy,
    and reference lineage are retained with every observation.
    """
    if not isinstance(annotations, dict):
        return

    annotation_items = annotations.get("dissociation_constants")
    if not isinstance(annotation_items, list) or not annotation_items:
        return

    properties = record.physicochemical_properties
    if not isinstance(properties, dict):
        return

    pka_records = properties.setdefault("pka", [])
    if not isinstance(pka_records, list):
        return

    pka_pattern = re.compile(
        r"\bp\s*K\s*a\s*(?P<index>\d+)?"
        r"(?:\s*\([^)]*\))?\s*(?:=|:)\s*"
        r"(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)",
        re.IGNORECASE,
    )

    added_count = 0

    for item in annotation_items:
        if not isinstance(item, dict):
            continue

        original_text = item.get("text")
        if not isinstance(original_text, str) or not original_text.strip():
            continue

        references = item.get("references")
        if not isinstance(references, list):
            references = []

        reference_records = item.get("reference_records")
        if not isinstance(reference_records, list):
            reference_records = []

        reference_numbers = item.get("reference_numbers")
        if not isinstance(reference_numbers, list):
            reference_numbers = []

        source_databases = []
        for reference in reference_records:
            if not isinstance(reference, dict):
                continue
            source_name = reference.get("SourceName")
            if isinstance(source_name, str) and source_name.strip():
                if source_name not in source_databases:
                    source_databases.append(source_name)

        for match in pka_pattern.finditer(original_text):
            try:
                numeric_value = float(match.group("value"))
            except (TypeError, ValueError, OverflowError):
                continue

            if not re.fullmatch(
                r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",
                match.group("value"),
            ):
                continue

            observation = {
                "value": numeric_value,
                "parameter": (
                    "pKa" + match.group("index")
                    if match.group("index")
                    else "pKa"
                ),
                "source": "PubChem PUG-View",
                "source_section_heading": item.get("source_section_heading"),
                "section_path": list(item.get("section_path", []))
                if isinstance(item.get("section_path"), list)
                else [],
                "original_text": original_text,
                "references": references.copy(),
                "reference_records": reference_records.copy(),
                "reference_numbers": reference_numbers.copy(),
            }

            if len(source_databases) == 1:
                observation["source_database"] = source_databases[0]
            elif source_databases:
                observation["source_databases"] = source_databases.copy()

            # Keep distinct source observations, while avoiding exact repeats
            # if the same PubChem annotation is encountered more than once.
            if observation not in pka_records:
                pka_records.append(observation)
                added_count += 1

    if added_count and properties.get("data_status") == "not_assessed":
        properties["data_status"] = "partially_assessed"


def _assess_chembl_molecular_identity(record, chembl):
    """
    Compare PubChem and ChEMBL InChIKey layers conservatively.

    Exact full-key agreement is required before ChEMBL enrichment is merged.
    A shared connectivity block with differing remaining layers is explicitly
    inconclusive, not a proven match and not a proven connectivity mismatch.
    """
    import re

    molecule = chembl.get("molecule") if isinstance(chembl, dict) else None
    molecule = molecule if isinstance(molecule, dict) else {}

    pubchem_key = (
        record.chemistry.get("inchikey")
        if isinstance(getattr(record, "chemistry", None), dict)
        else None
    )
    chembl_key = molecule.get("standard_inchi_key")

    def normalize(value):
        if not isinstance(value, str):
            return None
        value = value.strip().upper()
        return value if re.fullmatch(r"[A-Z]{14}-[A-Z]{10}-[A-Z]", value) else None

    pubchem_key = normalize(pubchem_key)
    chembl_key = normalize(chembl_key)

    if not pubchem_key or not chembl_key:
        return {
            "status": "inconclusive",
            "method": "inchikey_layer_comparison",
            "pubchem_inchikey_available": bool(pubchem_key),
            "chembl_inchikey_available": bool(chembl_key),
            "identity_verified": False,
            "reason": "Both sources must provide valid full InChIKeys.",
        }

    if pubchem_key == chembl_key:
        return {
            "status": "matched",
            "method": "full_inchikey_exact_match",
            "pubchem_inchikey": pubchem_key,
            "chembl_inchikey": chembl_key,
            "connectivity_match": True,
            "full_inchikey_match": True,
            "identity_verified": True,
            "reason": "Full standardized InChIKeys agree.",
        }

    pubchem_connectivity = pubchem_key.split("-")[0]
    chembl_connectivity = chembl_key.split("-")[0]

    if pubchem_connectivity != chembl_connectivity:
        return {
            "status": "mismatch",
            "method": "inchikey_connectivity_block_comparison",
            "pubchem_inchikey": pubchem_key,
            "chembl_inchikey": chembl_key,
            "connectivity_match": False,
            "full_inchikey_match": False,
            "identity_verified": False,
            "reason": "PubChem and ChEMBL InChIKey connectivity blocks differ.",
        }

    return {
        "status": "connectivity_match_layer_difference_inconclusive",
        "method": "inchikey_layer_comparison",
        "pubchem_inchikey": pubchem_key,
        "chembl_inchikey": chembl_key,
        "connectivity_match": True,
        "full_inchikey_match": False,
        "identity_verified": False,
        "reason": (
            "Connectivity blocks agree, but remaining InChIKey layers differ. "
            "Stereochemical, isotopic, protonation/charge, or other layer "
            "differences require further standardization."
        ),
    }


def _populate_chembl(record, chembl):

    if not isinstance(chembl, dict):
        return

    if chembl.get("status") != "success":
        return

    molecule = chembl.get("molecule")

    if isinstance(molecule, dict):

        if not record.chemistry.get(
            "molecular_formula"
        ):

            record.chemistry[
                "molecular_formula"
            ] = molecule.get(
                "molecular_formula"
            )

        if not record.chemistry.get(
            "molecular_weight"
        ):

            record.chemistry[
                "molecular_weight"
            ] = molecule.get(
                "molecular_weight"
            )

        if not record.chemistry.get(
            "smiles"
        ):

            record.chemistry[
                "smiles"
            ] = molecule.get(
                "canonical_smiles"
            )

        if not record.chemistry.get(
            "inchi"
        ):

            record.chemistry[
                "inchi"
            ] = molecule.get(
                "standard_inchi"
            )

        if not record.chemistry.get(
            "inchikey"
        ):

            record.chemistry[
                "inchikey"
            ] = molecule.get(
                "standard_inchi_key"
            )

        chembl_id = molecule.get(
            "chembl_id"
        )

        if chembl_id:

            record.chemistry[
                "other_identifiers"
            ]["chembl_id"] = chembl_id

        atc_codes = molecule.get(
            "atc_classifications"
        )

        if isinstance(atc_codes, list):

            record.classification[
                "chembl_atc_codes"
            ] = atc_codes

        if molecule.get(
            "first_approval"
        ) is not None:

            record.evidence[
                "chembl_first_approval"
            ] = molecule.get(
                "first_approval"
            )

        if molecule.get(
            "max_phase"
        ) is not None:

            record.evidence[
                "chembl_max_phase"
            ] = molecule.get(
                "max_phase"
            )


def _populate_pharmacodynamics_targets(
    record,
    pharmacodynamics
):

    if not isinstance(
        pharmacodynamics,
        dict
    ):
        return

    mechanisms = pharmacodynamics.get(
        "mechanisms"
    )

    if not isinstance(
        mechanisms,
        list
    ):
        return

    concise_targets = []

    for mechanism in mechanisms:

        if not isinstance(
            mechanism,
            dict
        ):
            continue

        target = mechanism.get(
            "target"
        )

        if not isinstance(
            target,
            dict
        ):
            continue

        if target.get(
            "status"
        ) != "success":
            continue

        target_id = target.get(
            "target_chembl_id"
        )

        preferred_name = target.get(
            "preferred_name"
        )

        if not target_id and not preferred_name:
            continue

        concise_target = {
            "target_chembl_id": target_id,
            "preferred_name": preferred_name,
            "target_type": target.get(
                "target_type"
            ),
            "organism": target.get(
                "organism"
            ),
            "tax_id": target.get(
                "tax_id"
            ),
            "status": target.get(
                "status"
            )
        }

        if concise_target not in concise_targets:

            concise_targets.append(
                concise_target
            )

    if concise_targets:

        record.pharmacology[
            "targets"
        ] = concise_targets


def _populate_who(record, who):

    if not isinstance(who, dict):
        return

    if who.get("status") != "success":
        return

    atc_code = who.get(
        "atc_code"
    )

    if atc_code:

        record.classification[
            "atc_code"
        ] = atc_code

    if who.get(
        "atc_classification"
    ) is not None:

        record.classification[
            "atc_classification"
        ] = who.get(
            "atc_classification"
        )

    if who.get(
        "ddd"
    ) is not None:

        record.classification[
            "who_ddd"
        ] = who.get(
            "ddd"
        )


def _normalize_classification_text(value):

    if not isinstance(value, str):
        return ""

    value = value.strip().lower()

    replacements = {
        "acetaminophen": "paracetamol",
    }

    return replacements.get(
        value,
        value
    )


def _collect_identity_names(
    medicine_name,
    identity,
    pubchem
):

    names = []

    if isinstance(medicine_name, str):
        names.append(medicine_name)

    if isinstance(identity, dict):

        for key in [
            "name",
            "preferred_name",
            "generic_name",
            "product_name"
        ]:

            value = identity.get(key)

            if isinstance(value, str):
                names.append(value)

        for key in [
            "synonyms",
            "brand_names"
        ]:

            values = identity.get(key)

            if isinstance(values, list):

                for value in values:

                    if isinstance(value, str):
                        names.append(value)

                    elif isinstance(value, list):

                        for nested in value:

                            if isinstance(
                                nested,
                                str
                            ):
                                names.append(nested)

    if isinstance(pubchem, dict):

        for key in [
            "synonyms",
            "synonym_list"
        ]:

            values = pubchem.get(key)

            if isinstance(values, list):

                for value in values:

                    if isinstance(value, str):
                        names.append(value)

    normalized = []

    for name in names:

        cleaned = _normalize_classification_text(
            name
        )

        if cleaned and cleaned not in normalized:

            normalized.append(cleaned)

    return normalized


def _who_name_matches_identity(
    who,
    identity_names
):

    if not isinstance(who, dict):
        return False

    who_name = _normalize_classification_text(
        who.get("medicine_name")
    )

    if not who_name:
        return False

    return who_name in identity_names


def _extract_atc4_codes(rxclass):

    if not isinstance(rxclass, dict):
        return []

    if rxclass.get("status") != "success":
        return []

    classes = rxclass.get("classes")

    if not isinstance(classes, list):
        return []

    codes = []

    for item in classes:

        if not isinstance(item, dict):
            continue

        class_id = item.get("class_id")

        class_type = item.get("class_type")

        if not isinstance(
            class_id,
            str
        ):
            continue

        class_id = class_id.strip()

        if not class_id:
            continue

        if class_type and class_type != "ATC1-4":
            continue

        if len(class_id) != 5:
            continue

        if class_id not in codes:

            codes.append(class_id)

    return codes


def _select_who_from_atc_branch(
    record,
    medicine_name,
    identity,
    pubchem,
    atc4_codes
):

    if not isinstance(
        atc4_codes,
        list
    ):
        return None

    identity_names = _collect_identity_names(
        medicine_name,
        identity,
        pubchem
    )

    validated_atc4_codes = []
    validated_atc5_codes = []
    matching_who = []

    for atc4_code in atc4_codes:

        if not isinstance(
            atc4_code,
            str
        ):
            continue

        atc4_code = atc4_code.strip()

        if len(atc4_code) != 5:
            continue

        who_branch = _safe_call(
            get_who_record_by_atc,
            atc4_code
        )

        if not isinstance(
            who_branch,
            dict
        ):
            continue

        if who_branch.get(
            "status"
        ) != "success":
            continue

        validated_atc4_codes.append(
            atc4_code
        )

        classification = who_branch.get(
            "atc_classification"
        )

        if not isinstance(
            classification,
            list
        ):
            continue

        candidate_codes = []

        for item in classification:

            if not isinstance(
                item,
                dict
            ):
                continue

            code = item.get("code")
            description = item.get(
                "description"
            )

            if not isinstance(
                code,
                str
            ):
                continue

            code = code.strip()

            if len(code) != 7:
                continue

            candidate_codes.append(
                {
                    "code": code,
                    "description": description
                }
            )

        for candidate in candidate_codes:

            code = candidate["code"]

            who = _safe_call(
                get_who_reference,
                medicine_name,
                code
            )

            if not isinstance(
                who,
                dict
            ):
                continue

            if who.get(
                "status"
            ) != "success":
                continue

            validated_atc5_codes.append(
                code
            )

            if _who_name_matches_identity(
                who,
                identity_names
            ):

                matching_who.append(
                    who
                )

    # A medicine can legitimately appear under multiple ATC branches,
    # including indication-specific classifications. Do not silently take
    # the first WHO record: that would make the selected DDD depend on
    # retrieval order rather than an explicit clinical/product context.
    unique_matches = []
    seen_match_keys = set()
    for candidate in matching_who:
        key = (
            candidate.get("atc_code"),
            repr(candidate.get("ddd")),
            candidate.get("medicine_name"),
        )
        if key not in seen_match_keys:
            seen_match_keys.add(key)
            unique_matches.append(candidate)

    primary_who = None
    if len(unique_matches) == 1:
        primary_who = unique_matches[0]
        _populate_who(record, primary_who)
    elif len(unique_matches) > 1:
        primary_who = {
            "status": "ambiguous",
            "source": "WHO ATC/DDD Index",
            "message": (
                "Multiple validated WHO ATC/DDD records match this medicine. "
                "No single ATC/DDD record was selected automatically."
            ),
            "medicine_name": medicine_name,
            "candidate_count": len(unique_matches),
            "candidates": [
                {
                    "medicine_name": item.get("medicine_name"),
                    "atc_code": item.get("atc_code"),
                    "ddd": item.get("ddd"),
                    "source_url": item.get("source_url"),
                }
                for item in unique_matches
            ],
        }

    if validated_atc4_codes:

        record.classification[
            "who_validated_atc4_codes"
        ] = validated_atc4_codes

    if validated_atc5_codes:

        record.classification[
            "who_validated_atc_codes"
        ] = list(
            dict.fromkeys(
                validated_atc5_codes
            )
        )

    return primary_who


def _populate_who_from_rxclass(
    record,
    medicine_name,
    identity,
    pubchem,
    rxclass_result=None,
):

    if not isinstance(
        identity,
        dict
    ):
        return {
            "status": "not_applicable",
            "message": "A validated RxNorm identity is required for WHO lookup."
        }, None

    rxnorm_id = identity.get(
        "rxnorm_id"
    )

    if not rxnorm_id:
        return {
            "status": "not_applicable",
            "message": "No RxNorm identifier is available for WHO ATC lookup."
        }, None

    rxclass = rxclass_result
    if rxclass is None:
        rxclass = _safe_call(
            get_atc_classes_by_rxcui,
            rxnorm_id
        )

    if not isinstance(rxclass, dict) or rxclass.get("status") != "success":
        return {
            "status": (rxclass.get("status", "error") if isinstance(rxclass, dict) else "error"),
            "message": (rxclass.get("message", "RxClass lookup failed.") if isinstance(rxclass, dict) else "RxClass returned an invalid response."),
            "rxnorm_id": rxnorm_id
        }, rxclass

    atc4_codes = _extract_atc4_codes(
        rxclass
    )

    if not atc4_codes:
        return {
            "status": "not_found",
            "message": "RxClass returned no ATC level 1-4 codes for this RxCUI.",
            "rxnorm_id": rxnorm_id
        }, rxclass

    who = _select_who_from_atc_branch(
        record,
        medicine_name,
        identity,
        pubchem,
        atc4_codes
    )

    if who is None:
        who = {
            "status": "not_found",
            "message": "WHO ATC/DDD records were checked, but no validated name-matching record was found.",
            "rxnorm_id": rxnorm_id,
            "atc4_codes_checked": atc4_codes
        }

    return who, rxclass


def _populate_fda(record, fda):

    if not isinstance(
        fda,
        dict
    ):
        return

    if fda.get(
        "status"
    ) != "success":
        return

    labels = fda.get(
        "labels",
        []
    )

    if not isinstance(
        labels,
        list
    ):
        return

    # openFDA generic-name searches may return multiple product labels.
    # Preserve their product-specific information separately rather than
    # assigning the first arbitrary product's clinical text to the ingredient.
    multiple_product_labels = len(labels) > 1
    label_evidence = record.evidence.setdefault("openfda_label_records", [])
    if not isinstance(label_evidence, list):
        label_evidence = []
        record.evidence["openfda_label_records"] = label_evidence

    for label in labels:

        if not isinstance(
            label,
            dict
        ):
            continue

        brand_names = label.get("brand_name") or []

        if isinstance(brand_names, str):
            brand_names = [brand_names]
        elif not isinstance(brand_names, list):
            brand_names = []

        existing_brand_names = record.identity.get("brand_names")
        if not isinstance(existing_brand_names, list):
            existing_brand_names = []
            record.identity["brand_names"] = existing_brand_names

        for brand_name in brand_names:
            if not isinstance(brand_name, str):
                continue
            brand_name = brand_name.strip()
            if brand_name and brand_name not in existing_brand_names:
                existing_brand_names.append(brand_name)

        label_evidence_item = {
            key: label.get(key)
            for key in (
                "application_number", "brand_name", "generic_name",
                "manufacturer_name", "product_type", "route", "substance_name",
                "rxcui", "product_ndc", "unii", "set_id", "id",
                "effective_time", "version", "indications_and_usage",
                "dosage_and_administration", "warnings", "boxed_warning",
                "contraindications", "warnings_and_precautions", "precautions",
                "adverse_reactions", "do_not_use", "pregnancy", "lactation",
                "pregnancy_or_breast_feeding", "pediatric_use", "geriatric_use",
                "use_in_specific_populations", "overdosage",
                "storage_and_handling", "inactive_ingredient", "pharm_class_moa",
            )
            if label.get(key) is not None
        }
        if label_evidence_item and label_evidence_item not in label_evidence:
            label_evidence.append(label_evidence_item)

        if multiple_product_labels:
            record.evidence["openfda_mapping_status"] = (
                "product_specific_labels_preserved_not_merged"
            )
            continue

        if not record.identity.get(
            "route"
        ):

            record.identity[
                "route"
            ] = _first_value(
                label.get(
                    "route"
                )
            )

        if not record.clinical_information[
            "indications"
        ]:

            indications = label.get(
                "indications_and_usage"
            )

            if indications:

                record.clinical_information[
                    "indications"
                ] = indications

        if not record.clinical_information[
            "administration_instructions"
        ]:

            dosage = label.get(
                "dosage_and_administration"
            )

            if dosage:

                record.clinical_information[
                    "administration_instructions"
                ] = dosage

        if not record.clinical_information[
            "warnings"
        ]:

            warnings = label.get(
                "warnings"
            )

            if warnings:

                record.clinical_information[
                    "warnings"
                ] = warnings

        if not record.special_populations[
            "pregnancy"
        ]:

            pregnancy = label.get(
                "pregnancy_or_breast_feeding"
            )

            if pregnancy:

                record.special_populations[
                    "pregnancy"
                ] = pregnancy

        if not record.safety[
            "storage"
        ]:

            storage = label.get(
                "storage_and_handling"
            )

            if storage:

                record.safety[
                    "storage"
                ] = storage

        inactive = label.get(
            "inactive_ingredient"
        )

        if inactive:

            record.safety[
                "inactive_ingredients"
            ] = inactive

        fda_rxcui = label.get(
            "rxcui"
        )

        if fda_rxcui:

            record.identity[
                "other_identifiers"
            ]["fda_rxcui"] = fda_rxcui

        product_ndc = label.get(
            "product_ndc"
        )

        if product_ndc:

            record.identity[
                "other_identifiers"
            ]["product_ndc"] = product_ndc

        unii = label.get(
            "unii"
        )

        if unii:

            record.identity[
                "other_identifiers"
            ]["unii"] = unii

        manufacturer = label.get(
            "manufacturer_name"
        )

        if manufacturer:

            record.identity[
                "other_identifiers"
            ]["manufacturer"] = manufacturer

        pharm_class_moa = label.get(
            "pharm_class_moa"
        )

        # openFDA represents pharm_class_moa as a list. Keep each class
        # as an individual string rather than nesting that list.
        if isinstance(pharm_class_moa, str):
            pharm_class_moa = [pharm_class_moa]
        elif not isinstance(pharm_class_moa, list):
            pharm_class_moa = []

        for pharmacological_class in pharm_class_moa:
            if not isinstance(pharmacological_class, str):
                continue
            pharmacological_class = pharmacological_class.strip()
            if (
                pharmacological_class
                and pharmacological_class not in record.classification[
                    "pharmacological_class"
                ]
            ):
                record.classification[
                    "pharmacological_class"
                ].append(pharmacological_class)

        # Do not promote FDA pharm_class_cs into the
        # medicine-level chemical_class field.
        #
        # The field is product-label classification data
        # and previously produced the suspicious:
        #
        #     Xanthines [CS]
        #
        # for acetaminophen.
        #
        # Until a validated chemical-class source is integrated,
        # absence of chemical-class evidence is preferable to
        # storing an unverified classification.


def _normalize_interaction_evidence_record(item):
    """Return a JSON-ready interaction evidence record or None.

    DailyMed extraction uses ADMEEvidence dataclasses. Keeping those objects
    inside DrugRecord.interactions is unsafe because downstream JSON encoders
    may stringify them, destroying the structured evidence contract.
    """
    if isinstance(item, dict):
        return item.copy()

    to_dict = getattr(item, "to_dict", None)
    if callable(to_dict):
        normalized = to_dict()
        if isinstance(normalized, dict):
            return normalized

    return None


def _populate_dailymed(
    record,
    sections_result
):

    if not isinstance(
        sections_result,
        dict
    ):
        return

    if sections_result.get(
        "status"
    ) != "success":
        return
    # Preserve selected DailyMed product-level route metadata.
    product_metadata = sections_result.get(
        "product_metadata"
    )

    if isinstance(product_metadata, dict):
        record.identity[
            "dailymed_product_metadata"
        ] = product_metadata

    sections = sections_result.get(
        "sections",
        []
    )

    if not isinstance(
        sections,
        list
    ):
        return

    section_map = {}

    for section in sections:

        if not isinstance(
            section,
            dict
        ):
            continue

        title = section.get(
            "title"
        )

        text = section.get(
            "text"
        )

        if title and text:

            # Preserve the source heading verbatim (lower-cased), and also
            # add a normalized alias for numbered FDA SPL headings such as
            # "8.4 Pediatric Use" or "5 WARNINGS AND PRECAUTIONS".
            original_heading = title.strip().lower()
            section_map[original_heading] = text

            normalized_heading = re.sub(
                r"^\s*\d+(?:\.\d+)*\s*",
                "",
                original_heading,
            ).strip()
            normalized_heading = re.sub(r"\s+", " ", normalized_heading)
            if normalized_heading:
                section_map.setdefault(normalized_heading, text)

            # FDA SPL commonly combines these topics under one heading.
            # Keep the full original section text; do not fabricate a split.
            if normalized_heading == "warnings and precautions":
                section_map.setdefault("warnings", text)

    if not record.clinical_information[
        "indications"
    ]:

        for key in [
            "indications and usage",
            "uses"
        ]:

            if key in section_map:

                record.clinical_information[
                    "indications"
                ] = section_map[
                    key
                ]

                break

    if not record.clinical_information[
        "contraindications"
    ]:

        if "contraindications" in section_map:

            record.clinical_information[
                "contraindications"
            ] = section_map[
                "contraindications"
            ]

    if not record.clinical_information[
        "warnings"
    ]:

        if "warnings" in section_map:

            record.clinical_information[
                "warnings"
            ] = section_map[
                "warnings"
            ]

    if not record.clinical_information[
        "precautions"
    ]:

        if "precautions" in section_map:

            record.clinical_information[
                "precautions"
            ] = section_map[
                "precautions"
            ]

    if not record.clinical_information[
        "adverse_reactions"
    ]:

        if "adverse reactions" in section_map:

            record.clinical_information[
                "adverse_reactions"
            ] = section_map[
                "adverse reactions"
            ]

    if not record.clinical_information[
        "administration_instructions"
    ]:

        for key in [
            "dosage and administration",
            "directions"
        ]:

            if key in section_map:

                record.clinical_information[
                    "administration_instructions"
                ] = section_map[
                    key
                ]

                break

    if not record.safety[
        "storage"
    ]:

        for key in [
            "storage and handling",
            "other information"
        ]:

            if key in section_map:

                record.safety[
                    "storage"
                ] = section_map[
                    key
                ]

                break

    if not record.safety[
        "inactive_ingredients"
    ]:

        if "inactive ingredients" in section_map:

            record.safety[
                "inactive_ingredients"
            ] = section_map[
                "inactive ingredients"
            ]

    # ---------------------------------------------
    # DailyMed Pregnancy and Lactation Mapping
    # Supports numbered SPL headings such as
    # "8.1 Pregnancy" and "8.2 Lactation".
    # Original section text is preserved.
    # ---------------------------------------------

    if not record.special_populations["pregnancy"]:
        for key, text in section_map.items():
            normalized = key.strip().lower()

            if normalized == "pregnancy" or normalized.endswith(" pregnancy"):
                record.special_populations["pregnancy"] = text.strip()
                break

    if not record.special_populations["lactation"]:
        for key, text in section_map.items():
            normalized = key.strip().lower()

            if (
                normalized in ("lactation", "nursing mothers")
                or normalized.endswith(" lactation")
            ):
                record.special_populations["lactation"] = text.strip()
                break

    # ---------------------------------------------
    # Additional DailyMed Clinical Safety Domains
    # ---------------------------------------------

    safety_section_mapping = {
        "pediatric": {
            "destination": record.special_populations,
            "field": "pediatric",
            "headings": [
                "pediatric use",
                "pediatric patients",
                "use in pediatric patients",
            ],
        },
        "geriatric": {
            "destination": record.special_populations,
            "field": "geriatric",
            "headings": [
                "geriatric use",
                "geriatric patients",
                "use in geriatric patients",
            ],
        },
        "renal": {
            "destination": record.special_populations,
            "field": "renal",
            "headings": [
                "renal impairment",
                "use in patients with renal impairment",
                "renal insufficiency",
            ],
        },
        "hepatic": {
            "destination": record.special_populations,
            "field": "hepatic",
            "headings": [
                "hepatic impairment",
                "use in patients with hepatic impairment",
                "hepatic insufficiency",
            ],
        },
        "overdose": {
            "destination": record.safety,
            "field": "overdose",
            "headings": [
                "overdosage",
                "overdose",
            ],
        },
        "toxicity": {
            "destination": record.safety,
            "field": "toxicity",
            "headings": [
                "toxicity",
            ],
        },
    }

    for domain, config in safety_section_mapping.items():

        destination = config["destination"]
        field = config["field"]

        if destination.get(field) not in (None, "", [], {}):
            continue

        for heading in config["headings"]:

            text = section_map.get(heading)

            if isinstance(text, str) and text.strip():

                destination[field] = text.strip()
                break

    # Boxed warnings are retained separately from general warnings.
    boxed_warning_text = section_map.get("boxed warning")

    if (
        isinstance(boxed_warning_text, str)
        and boxed_warning_text.strip()
    ):
        if not record.safety["important_warnings"]:
            record.safety["important_warnings"] = [
                boxed_warning_text.strip()
            ]


    # ---------------------------------------------
    # Verified pharmacokinetics pipeline
    # ---------------------------------------------

    extracted_adme = _safe_call(
        extract_adme_from_sections,
        sections
    )

    if isinstance(
        extracted_adme,
        dict
    ):

        mapped_adme = _safe_call(
            map_dailymed_to_adme,
            extracted_adme
        )

        if isinstance(
            mapped_adme,
            dict
        ):

            existing_pk = record.pharmacology.get(
                "pharmacokinetics"
            )

            if not isinstance(
                existing_pk,
                dict
            ):

                existing_pk = {}

                record.pharmacology[
                    "pharmacokinetics"
                ] = existing_pk

            # Preserve explicit quantitative PK observations separately
            # from the frozen ADME schema. Values remain source strings with
            # units and original label wording; no unit conversion or
            # route/population inference is performed here.
            quantitative_pk = extracted_adme.get(
                "quantitative_parameters", []
            )
            if isinstance(quantitative_pk, list):
                existing_pk["quantitative_parameters"] = [
                    item for item in quantitative_pk
                    if isinstance(item, dict)
                    and item.get("parameter")
                    and item.get("value") is not None
                    and item.get("unit")
                    and item.get("source_text")
                ]

            # Preserve the verified ADME mapper output
            # as the medicine-level DailyMed PK evidence.
            #
            # This replaces the previous incorrect behavior
            # that merely appended the entire PK section to
            # absorption.other_information.

            for section_name in [
                "absorption",
                "distribution",
                "metabolism",
                "elimination",
                "excretion"
            ]:

                mapped_section = mapped_adme.get(
                    section_name
                )

                if not isinstance(
                    mapped_section,
                    dict
                ):
                    continue

                if (
                    section_name == "elimination"
                    and "excretion" in existing_pk
                    and "excretion" not in mapped_adme
                ):

                    target_section_name = "excretion"

                else:

                    target_section_name = section_name

                existing_pk[
                    target_section_name
                ] = mapped_section

            if mapped_adme.get(
                "source"
            ):

                existing_pk[
                    "source"
                ] = mapped_adme.get(
                    "source"
                )

            if mapped_adme.get(
                "status"
            ):

                existing_pk[
                    "status"
                ] = mapped_adme.get(
                    "status"
                )

            if mapped_adme.get(
                "pharmacokinetics_source_found"
            ) is not None:

                existing_pk[
                    "pharmacokinetics_source_found"
                ] = mapped_adme.get(
                    "pharmacokinetics_source_found"
                )
            # Store field-level DailyMed ADME evidence
            dailymed_evidence = _safe_call(
                map_dailymed_to_evidence,
                mapped_adme,
                sections
            )

            if isinstance(
                dailymed_evidence,
                dict
            ):

                _store_adme_evidence(
                    existing_pk,
                    dailymed_evidence
                )
    # ---------------------------------------------
    # Pharmacodynamics
    # ---------------------------------------------

    dailymed_pharmacodynamics = (
        get_pharmacodynamics_from_sections(
            sections
        )
    )

    if isinstance(
        dailymed_pharmacodynamics,
        dict
    ):

        _merge_pharmacodynamics_source(
            record,
            "dailymed",
            dailymed_pharmacodynamics,
        )

    # ---------------------------------------------
    # DailyMed Drug-Drug Interaction Evidence
    # ---------------------------------------------

    dailymed_ddi = _safe_call(
        extract_dailymed_ddi_evidence,
        sections,
        raw_xml=sections_result.get("raw_xml")
    )

    if isinstance(dailymed_ddi, dict):

        ddi_records = record.interactions.get(
            "drug_drug"
        )

        if not isinstance(ddi_records, list):
            ddi_records = []
            record.interactions["drug_drug"] = ddi_records

        for category in (
            "sections",
            "individual_interactions",
            "class_level_interactions"
        ):

            records = dailymed_ddi.get(category, [])

            if isinstance(records, list):
                for item in records:
                    evidence_record = _normalize_interaction_evidence_record(item)
                    if evidence_record is not None and evidence_record not in ddi_records:
                        ddi_records.append(evidence_record)

    # Reciprocal clinical PK interactions (e.g. abrocitinib as perpetrator)
    # are a distinct extraction pathway from conventional section 4 DDI text.
    # Preserve the full ADMEEvidence structure so the evidence engine can
    # inventory and normalize both the value and its provenance.
    label_metadata = sections_result.get("label_metadata", {})
    if not isinstance(label_metadata, dict):
        label_metadata = {}

    reciprocal_pk = _safe_call(
        extract_dailymed_reciprocal_pk_evidence,
        sections_result.get("raw_xml"),
        setid=sections_result.get("selected_setid"),
        spl_version=label_metadata.get("spl_version"),
    )

    if isinstance(reciprocal_pk, dict):
        reciprocal_records = reciprocal_pk.get(
            "individual_interactions", []
        )

        if isinstance(reciprocal_records, list):
            for item in reciprocal_records:
                if hasattr(item, "to_dict") and callable(item.to_dict):
                    item = item.to_dict()

                if not isinstance(item, dict):
                    continue

                if item not in ddi_records:
                    ddi_records.append(item)



def _populate_logd_interpretation(record):
    """
    Derive a structured interpretation from the LogD observations already
    attached to the DrugRecord.

    Original observations remain in physicochemical_properties["logd"].
    The interpretation is stored separately and never replaces source data.
    """
    properties = getattr(record, "physicochemical_properties", None)
    if not isinstance(properties, dict):
        return {
            "schema_version": "1.0",
            "status": "not_assessed",
            "message": "Physicochemical properties are unavailable.",
        }

    observations = properties.get("logd")
    if not isinstance(observations, list):
        observations = []

    result = _safe_call(
        interpret_logd_observations,
        observations,
    )

    if isinstance(result, dict):
        properties["logd_interpretation"] = result
        return result

    error_result = {
        "schema_version": "1.0",
        "status": "error",
        "message": "LogD interpretation did not return a valid result.",
    }
    properties["logd_interpretation"] = error_result
    return error_result


def _build_downstream_retrieval_operations(identity, pubchem):
    """Build only provider requests whose upstream identity gates are satisfied.

    RxClass requires a resolved RxNorm concept. PubChem PUG-View requires a
    PubChem CID accepted by the PubChem identity validator. Missing gates are
    represented as not_applicable by the caller, never as empty evidence.
    """
    operations = {}

    rxnorm_id = (
        identity.get("rxnorm_id")
        if isinstance(identity, dict) and identity.get("status") == "success"
        else None
    )
    if rxnorm_id:
        operations["RxClass"] = (
            get_atc_classes_by_rxcui,
            (rxnorm_id,),
            {},
        )

    pubchem_cid = _eligible_pubchem_cid(pubchem)
    if pubchem_cid:
        operations["PubChem PUG-View"] = (
            get_pug_view_record_by_cid,
            (pubchem_cid,),
            {},
        )

    return operations


def aggregate_medicine(
    medicine_name
):

    lookup_started = perf_counter()
    record = DrugRecord()

    # ---------------------------------------------
    # 1. Canonical identity
    # ---------------------------------------------

    identity = _timed_safe_call(
        record, "RxNorm / Identity Resolver",
        resolve_medication_identity, medicine_name
    )

    _add_source(
        record,
        "RxNorm / Identity Resolver",
        identity
    )

    _populate_identity(
        record,
        identity
    )

    if not isinstance(
        identity,
        dict
    ):
        _finalize_performance(record, lookup_started)
        _finalize_evidence_assessment(record)
        return record

    if identity.get(
        "status"
    ) != "success":

        _finalize_performance(record, lookup_started)
        _finalize_evidence_assessment(record)
        return record

    # A product-level match is safe for ingredient-level enrichment only
    # when exactly one ingredient has been resolved to an RxNorm concept.
    # Combination products must not be queried as if they were one molecule.
    if (
        identity.get("type") == "product_or_brand"
        and identity.get("resolution_scope") != "single_ingredient_product"
    ):
        for source_name in (
            "PubChem", "PubChem PUG-View", "ChEMBL",
            "Experimental LogD Dataset", "RxClass",
            "WHO ATC/DDD Index", "openFDA", "DailyMed"
        ):
            _add_source(record, source_name, {
                "status": "not_applicable",
                "message": (
                    "Product identity was resolved, but a unique ingredient "
                    "identity is required for this enrichment path."
                )
            })
        _finalize_performance(record, lookup_started)
        _finalize_evidence_assessment(record)
        return record

    canonical_name = (
        identity.get(
            "name"
        )
        or medicine_name
    )

    # ---------------------------------------------
    # 2. Independent provider retrieval
    #
    # These four source requests require the resolved ingredient name but
    # do not depend on one another. Retrieve them concurrently, then merge
    # their payloads below on this thread. WHO remains downstream of RxNorm
    # and the PubChem identity context; PUG-View remains gated by a validated
    # PubChem CID.
    # ---------------------------------------------

    independent_results = _parallel_safe_calls(
        record,
        {
            "PubChem": (
                get_pubchem_record,
                (canonical_name,),
                {"expected_rxnorm_id": identity.get("rxnorm_id")},
            ),
            "ChEMBL": (
                get_chembl_record,
                (canonical_name,),
                {},
            ),
            "openFDA": (
                get_fda_label_by_generic_name,
                (canonical_name,),
                {},
            ),
            "DailyMed": (
                get_retrievable_sections,
                (canonical_name,),
                {},
            ),
        },
    )

    pubchem = independent_results["PubChem"]

    _add_source(
        record,
        "PubChem",
        pubchem
    )

    _populate_pubchem(
        record,
        pubchem
    )

    _populate_pubchem_physicochemical(
        record,
        pubchem
    )

    # ---------------------------------------------
    # 3. ChEMBL
    # ---------------------------------------------

    chembl = independent_results["ChEMBL"]

    _add_source(
        record,
        "ChEMBL",
        chembl
    )

    chembl_identity_assessment = _assess_chembl_molecular_identity(
        record,
        chembl
    )
    record.evidence["chembl_molecular_identity_assessment"] = (
        chembl_identity_assessment
    )

    # A structural mismatch is a hard stop: do not merge ChEMBL molecule,
    # target, mechanism, or activity evidence into this molecular profile.
    if chembl_identity_assessment.get("status") not in {
        "mismatch",
        "connectivity_match_layer_difference_inconclusive",
    }:
        _populate_chembl(
            record,
            chembl
        )

    # ---------------------------------------------
    # 3A. Experimental LogD Dataset
    #
    # Run only after PubChem and ChEMBL have had an opportunity to
    # populate the molecular structure. The matcher independently
    # enforces active-ingredient identity, exact normalized naming,
    # and canonical-SMILES agreement.
    # ---------------------------------------------

    logd_result = _safe_call(
        attach_logd_observations,
        record
    )

    _add_source(
        record,
        "Experimental LogD Dataset",
        logd_result
    )

    # Derive an interpretation without changing the original observations.
    _populate_logd_interpretation(record)

    # ---------------------------------------------
    # 3B. Pharmacodynamics
    # ---------------------------------------------

    pharmacodynamics = build_chembl_pharmacodynamics(
        chembl
    )

    if chembl_identity_assessment.get("status") != "mismatch":
        _merge_pharmacodynamics_source(
            record,
            "chembl",
            pharmacodynamics,
        )
        _populate_pharmacodynamics_targets(
            record,
            pharmacodynamics
        )

    # Retrieve only sources whose upstream identity prerequisites are met.
    # Worker threads return payloads; all record mutation remains sequential.
    retrieval_operations = _build_downstream_retrieval_operations(
        identity, pubchem
    )
    downstream_results = _parallel_safe_calls(record, retrieval_operations)

    rxclass_result = downstream_results.get(
        "RxClass",
        {
            "status": "not_applicable",
            "source": "RxClass",
            "message": "A resolved RxNorm identifier is required for RxClass lookup.",
        },
    )
    pubchem_pugview = downstream_results.get(
        "PubChem PUG-View",
        {
            "status": "not_applicable",
            "source": "PubChem PUG-View",
            "record": {},
            "message": "A validated PubChem CID is required for PUG-View lookup.",
        },
    )

    # ---------------------------------------------
    # 4. WHO
    #
    # RxClass payload retrieval is overlapped with PubChem PUG-View
    # retrieval after their respective identity gates. WHO branch selection
    # and all DrugRecord mutation remain sequential on this thread.
    # ---------------------------------------------

    who_started = perf_counter()
    who, rxclass = _populate_who_from_rxclass(
        record, canonical_name, identity, pubchem,
        rxclass_result=rxclass_result,
    )
    performance = record.evidence.setdefault("performance", {})
    source_timings = performance.setdefault("source_timings", {})
    source_timings["WHO ATC/DDD Index"] = {
        "duration_seconds": round(perf_counter() - who_started, 4),
        "status": who.get("status") if isinstance(who, dict) else "unknown",
    }

    if isinstance(
        rxclass,
        dict
    ):

        _add_source(
            record,
            "RxClass",
            rxclass
        )

    _add_source(
        record,
        "WHO ATC/DDD Index",
        who
    )

    # ---------------------------------------------
    # 5. openFDA
    # ---------------------------------------------

    fda = independent_results["openFDA"]

    _add_source(
        record,
        "openFDA",
        fda
    )

    _populate_fda(
        record,
        fda
    )

    # ---------------------------------------------
    # 6. DailyMed
    # ---------------------------------------------

    dailymed = independent_results["DailyMed"]

    _add_source(
        record,
        "DailyMed",
        dailymed
    )

    if isinstance(
        dailymed,
        dict
    ):

        if dailymed.get(
            "status"
        ) == "success":

            _populate_dailymed(
                record,
                dailymed
            )

    # ---------------------------------------------
    # 6A. Multi-source Mechanism of Action
    # ---------------------------------------------

    pubchem_cid = _eligible_pubchem_cid(pubchem)

    # PUG-View is a distinct upstream retrieval operation. Include its
    # outcome in the source inventory as well as the performance timings so
    # consumers can distinguish retrieval failure from an empty annotation.
    _add_source(
        record,
        "PubChem PUG-View",
        pubchem_pugview,
    )

    # ---------------------------------------------
    # 6B. PubChem ADME Evidence Integration
    # ---------------------------------------------

    if (
        isinstance(pubchem_pugview, dict)
        and pubchem_pugview.get("status") == "success"
        and isinstance(
            pubchem_pugview.get("record"),
            dict
        )
    ):

        # PubChem toxicology annotations are retained as source evidence only.
        # They are not converted into clinical hazard conclusions or used to
        # infer safety when a section is absent.
        extracted_toxicology = _safe_call(
            extract_pubchem_toxicology_annotations,
            pubchem_pugview["record"],
        )
        if isinstance(extracted_toxicology, dict):
            record.safety["pubchem_toxicology_evidence"] = extracted_toxicology

        # Physicochemical annotations are extracted independently from ADME.
        extracted_physicochemical = _safe_call(
            extract_pubchem_physicochemical_annotations,
            pubchem_pugview
        )
        if isinstance(extracted_physicochemical, dict):
            _populate_pubchem_pka_annotations(
                record,
                extracted_physicochemical
            )
            _populate_pubchem_physical_annotations(
                record,
                extracted_physicochemical
            )

        extracted_pubchem_adme = _safe_call(
            extract_pubchem_adme,
            pubchem_pugview["record"]
        )

        if isinstance(
            extracted_pubchem_adme,
            dict
        ):

            mapped_pubchem_adme = _safe_call(
                map_pubchem_to_adme,
                extracted_pubchem_adme
            )

            if isinstance(
                mapped_pubchem_adme,
                dict
            ):

                existing_pk = record.pharmacology.get(
                    "pharmacokinetics"
                )

                if not isinstance(existing_pk, dict):
                    existing_pk = {}
                    record.pharmacology[
                        "pharmacokinetics"
                    ] = existing_pk

                # Populate normalized PK fields without overwriting
                # values already supplied by DailyMed.
                _merge_pubchem_adme_into_pk(
                    existing_pk,
                    mapped_pubchem_adme
                )

                # Evidence storage is independent of value mapping.
                pubchem_adme_evidence = _safe_call(
                    map_pubchem_to_evidence,
                    extracted_pubchem_adme,
                    mapped_pubchem_adme
                )

                if isinstance(pubchem_adme_evidence, dict):
                    _store_adme_evidence(
                        existing_pk,
                        pubchem_adme_evidence
                    )

    dailymed_pd = None
    stored_pd = record.pharmacology.get("pharmacodynamics")
    if isinstance(stored_pd, dict):
        dailymed_pd = stored_pd.get("dailymed")

    moa_record, normalized_chembl_pd = build_moa_record(
        pubchem_pugview=pubchem_pugview,
        dailymed_pd=dailymed_pd,
        chembl_record=chembl,
        normalized_chembl_pd=pharmacodynamics,
    )

    record.pharmacology[
        "mechanism_of_action"
    ] = moa_record

    # Retain source-specific MoA results beside the existing PD data.
    if isinstance(stored_pd, dict):
        stored_pd["moa_source_results"] = moa_record.get(
            "source_results", {}
        )

    # ---------------------------------------------
    # 6C. Clinical Safety Intelligence
    # ---------------------------------------------
    # Preserve label safety sections as separate, provenance-attributed
    # records. This does not infer severity or treat missing sections as safe.
    record.safety["clinical_safety_intelligence"] = _safe_call(
        build_clinical_safety_intelligence,
        dailymed_result=dailymed,
        openfda_result=fda,
    )
    # Keep dosing/regimen label evidence in its own contract. It is not a
    # prescription engine and does not calculate patient-specific doses.
    record.safety["clinical_dosing_intelligence"] = _safe_call(
        build_clinical_dosing_intelligence,
        dailymed_result=dailymed,
        openfda_result=fda,
    )

    # Map existing source-backed PK and toxicology evidence into the ADMET
    # contract. This is evidence organization only; no prediction is created.
    from engine.admet_evidence import populate_admet_evidence
    record.admet["evidence_mapping"] = populate_admet_evidence(
        record,
        record.safety.get("pubchem_toxicology_evidence"),
    )

    # ---------------------------------------------
    # 7. Central Evidence Assessment
    # ---------------------------------------------

    _finalize_performance(record, lookup_started)
    _finalize_evidence_assessment(record)

    return record


def aggregate_medicine_dict(
    medicine_name
):

    record = aggregate_medicine(
        medicine_name
    )

    return record.to_dict()