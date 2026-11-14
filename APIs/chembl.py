import requests


CHEMBL_BASE_URL = "https://www.ebi.ac.uk/chembl/api/data"
DEFAULT_TIMEOUT = 20


def _get_json(endpoint, params=None, timeout=DEFAULT_TIMEOUT):
    """Send a GET request to the ChEMBL API."""

    url = f"{CHEMBL_BASE_URL}/{endpoint}"

    try:
        response = requests.get(
            url,
            params=params,
            timeout=timeout
        )

        response.raise_for_status()

        return {
            "status": "success",
            "data": response.json()
        }

    except requests.exceptions.Timeout:
        return {
            "status": "error",
            "error": "timeout",
            "message": "ChEMBL request timed out."
        }

    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "error": "request_error",
            "message": str(e)
        }

    except ValueError:
        return {
            "status": "error",
            "error": "invalid_json",
            "message": "ChEMBL returned invalid JSON."
        }


def search_molecule(medicine_name, limit=10):
    """Search ChEMBL for a medicine."""

    if not medicine_name:
        return {
            "status": "error",
            "error": "invalid_input",
            "message": "Medicine name is required."
        }

    result = _get_json(
        "molecule/search.json",
        params={
            "q": medicine_name,
            "limit": limit
        }
    )

    if result["status"] != "success":
        return result

    molecules = result["data"].get("molecules", [])

    if not molecules:
        return {
            "status": "not_found",
            "query": medicine_name,
            "results": []
        }

    results = []

    for molecule in molecules:
        results.append({
            "chembl_id": molecule.get("molecule_chembl_id"),
            "preferred_name": molecule.get("pref_name"),
            "molecule_type": molecule.get("molecule_type"),
            "max_phase": molecule.get("max_phase"),
            "therapeutic_flag": molecule.get("therapeutic_flag")
        })

    return {
        "status": "success",
        "query": medicine_name,
        "results": results
    }


def get_molecule(chembl_id):
    """Get detailed information about a ChEMBL molecule."""

    if not chembl_id:
        return {
            "status": "error",
            "error": "invalid_input",
            "message": "ChEMBL molecule ID is required."
        }

    result = _get_json(
        f"molecule/{chembl_id}.json"
    )

    if result["status"] != "success":
        return result

    molecule = result["data"]

    properties = molecule.get("molecule_properties") or {}
    structures = molecule.get("molecule_structures") or {}

    return {
        "status": "success",
        "chembl_id": molecule.get("molecule_chembl_id"),
        "preferred_name": molecule.get("pref_name"),
        "molecule_type": molecule.get("molecule_type"),
        "first_approval": molecule.get("first_approval"),
        "max_phase": molecule.get("max_phase"),
        "therapeutic_flag": molecule.get("therapeutic_flag"),
        "withdrawn_flag": molecule.get("withdrawn_flag"),
        "molecular_formula": properties.get("full_molformula"),
        "molecular_weight": properties.get("full_mwt"),
        "canonical_smiles": structures.get("canonical_smiles"),
        "standard_inchi": structures.get("standard_inchi"),
        "standard_inchi_key": structures.get("standard_inchi_key"),
        "atc_classifications": molecule.get(
            "atc_classifications",
            []
        ),
        "synonyms": molecule.get(
            "molecule_synonyms",
            []
        ),
        "raw_record": molecule
    }


def get_mechanisms(chembl_id):
    """Get mechanism-of-action information for a molecule."""

    if not chembl_id:
        return {
            "status": "error",
            "error": "invalid_input",
            "message": "ChEMBL molecule ID is required."
        }

    result = _get_json(
        "mechanism.json",
        params={
            "molecule_chembl_id": chembl_id
        }
    )

    if result["status"] != "success":
        return result

    mechanisms = result["data"].get(
        "mechanisms",
        []
    )

    if not mechanisms:
        return {
            "status": "not_found",
            "chembl_id": chembl_id,
            "mechanisms": []
        }

    cleaned = []

    for mechanism in mechanisms:
        cleaned.append({
            "molecule_chembl_id": mechanism.get(
                "molecule_chembl_id"
            ),
            "target_chembl_id": mechanism.get(
                "target_chembl_id"
            ),
            "action_type": mechanism.get(
                "action_type"
            ),
            "mechanism_of_action": mechanism.get(
                "mechanism_of_action"
            ),
            "direct_interaction": mechanism.get(
                "direct_interaction"
            ),
            "molecular_mechanism": mechanism.get(
                "molecular_mechanism"
            ),
            "disease_efficacy": mechanism.get(
                "disease_efficacy"
            ),
            "mechanism_comment": mechanism.get(
                "mechanism_comment"
            ),
            "selectivity_comment": mechanism.get(
                "selectivity_comment"
            ),
            "binding_site_comment": mechanism.get(
                "binding_site_comment"
            ),
            "mechanism_refs": mechanism.get(
                "mechanism_refs",
                []
            )
        })

    return {
        "status": "success",
        "chembl_id": chembl_id,
        "mechanisms": cleaned,
        "count": len(cleaned)
    }


def get_target(target_chembl_id):
    """Get detailed information about a ChEMBL target."""

    if not target_chembl_id:
        return {
            "status": "error",
            "error": "invalid_input",
            "message": "Target ChEMBL ID is required."
        }

    result = _get_json(
        f"target/{target_chembl_id}.json"
    )

    if result["status"] != "success":
        return result

    target = result["data"]

    components = target.get(
        "target_components",
        []
    )

    cleaned_components = []

    for component in components:
        cleaned_components.append({
            "accession": component.get(
                "accession"
            ),
            "component_type": component.get(
                "component_type"
            ),
            "component_description": component.get(
                "component_description"
            ),
            "target_component_synonyms": component.get(
                "target_component_synonyms",
                []
            ),
            "target_component_xrefs": component.get(
                "target_component_xrefs",
                []
            )
        })

    return {
        "status": "success",
        "target_chembl_id": target.get(
            "target_chembl_id"
        ),
        "preferred_name": target.get(
            "pref_name"
        ),
        "target_type": target.get(
            "target_type"
        ),
        "organism": target.get(
            "organism"
        ),
        "tax_id": target.get(
            "tax_id"
        ),
        "species_group_flag": target.get(
            "species_group_flag"
        ),
        "target_components": cleaned_components,
        "cross_references": target.get(
            "cross_references",
            []
        ),
        "raw_record": target
    }


def get_bioactivities(chembl_id, limit=10):
    """
    Get supporting ChEMBL bioactivity records.

    These records are evidence and are not automatically
    interpreted as clinical efficacy.
    """

    if not chembl_id:
        return {
            "status": "error",
            "error": "invalid_input",
            "message": "ChEMBL molecule ID is required."
        }

    result = _get_json(
        "activity.json",
        params={
            "molecule_chembl_id": chembl_id,
            "limit": limit
        }
    )

    if result["status"] != "success":
        return result

    activities = result["data"].get(
        "activities",
        []
    )

    cleaned = []

    for activity in activities:
        cleaned.append({
            "activity_chembl_id": activity.get(
                "activity_chembl_id"
            ),
            "molecule_chembl_id": activity.get(
                "molecule_chembl_id"
            ),
            "target_chembl_id": activity.get(
                "target_chembl_id"
            ),
            "assay_chembl_id": activity.get(
                "assay_chembl_id"
            ),
            "document_chembl_id": activity.get(
                "document_chembl_id"
            ),
            "standard_type": activity.get(
                "standard_type"
            ),
            "standard_value": activity.get(
                "standard_value"
            ),
            "standard_units": activity.get(
                "standard_units"
            ),
            "pchembl_value": activity.get(
                "pchembl_value"
            ),
            "activity_comment": activity.get(
                "activity_comment"
            ),
            "standard_relation": activity.get("standard_relation"),
            "standard_text": activity.get("standard_text"),
            "assay_description": activity.get("assay_description"),
            "assay_type": activity.get("assay_type"),
            "assay_type_description": activity.get("assay_type_description"),
            "assay_organism": activity.get("assay_organism"),
            "assay_tax_id": activity.get("assay_tax_id"),
            "bao_label": activity.get("bao_label"),
            "target_pref_name": activity.get("target_pref_name"),
            "target_organism": activity.get("target_organism"),
            "target_tax_id": activity.get("target_tax_id"),
            "document_year": activity.get("document_year"),
            "document_journal": activity.get("document_journal"),
            "data_validity_comment": activity.get("data_validity_comment"),
            "potential_duplicate": activity.get("potential_duplicate"),
            "confidence_score": activity.get("confidence_score"),
            "src_id": activity.get("src_id"),
            "record_id": activity.get("record_id")
        })

    return {
        "status": "success",
        "chembl_id": chembl_id,
        "activities": cleaned,
        "count": len(cleaned),
        "requested_limit": limit,
        "may_be_truncated": len(cleaned) >= limit
    }


def get_pharmacology_record(chembl_id):
    """
    Build a structured ChEMBL pharmacology record.

    Molecule
    + Mechanism
    + Target
    + Bioactivity evidence
    """

    molecule = get_molecule(chembl_id)

    if molecule["status"] != "success":
        return molecule

    mechanisms = get_mechanisms(chembl_id)

    if mechanisms["status"] not in [
        "success",
        "not_found"
    ]:
        return mechanisms

    activities = get_bioactivities(
        chembl_id,
        limit=10
    )

    if activities["status"] != "success":
        # Preserve the retrieval failure separately from the overall
        # molecule/mechanism record status. Missing activity data must not
        # be mistaken for a successful search with zero results.
        activities = {
            "status": activities.get("status", "error"),
            "error": activities.get("error"),
            "message": activities.get("message"),
            "activities": [],
            "count": 0,
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": False,
        }

    target_records = []
    seen_targets = set()

    for mechanism in mechanisms.get(
        "mechanisms",
        []
    ):
        target_id = mechanism.get(
            "target_chembl_id"
        )

        if not target_id:
            continue

        if target_id in seen_targets:
            continue

        seen_targets.add(target_id)

        target = get_target(target_id)

        target_records.append({
            "target_chembl_id": target_id,
            "target": target
        })

    return {
        "status": "success",
        "source": "ChEMBL",
        "molecule": molecule,
        "mechanisms": mechanisms.get(
            "mechanisms",
            []
        ),
        "targets": target_records,
        "bioactivities": activities.get(
            "activities",
            []
        ),
        "bioactivity_retrieval": {
            "status": activities.get("status", "not_available"),
            "error": activities.get("error"),
            "message": activities.get("message"),
            "count": activities.get("count", 0),
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": activities.get("may_be_truncated")
        }
    }



def _normalize_molecule_name(value):
    """Normalize a molecule label for conservative exact matching."""
    import re
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]+", "", str(value).casefold())


def select_molecule_candidate(search_result, requested_name=None):
    """
    Select a ChEMBL molecule without silently accepting ambiguous hits.

    Exact preferred-name matches take priority. If there is no exact match,
    a unique therapeutic candidate may be used. Multiple plausible hits are
    returned as ambiguous rather than choosing whichever ChEMBL lists first.
    """
    if not isinstance(search_result, dict):
        return {"status": "error", "error": "invalid_search_result"}

    results = search_result.get("results", [])
    if not isinstance(results, list):
        return {"status": "error", "error": "invalid_search_results"}

    candidates = [
        item for item in results
        if isinstance(item, dict) and item.get("chembl_id")
    ]
    if not candidates:
        return {"status": "not_found", "candidate_count": 0}

    requested_key = _normalize_molecule_name(requested_name)
    exact = [
        item for item in candidates
        if requested_key and _normalize_molecule_name(item.get("preferred_name")) == requested_key
    ]

    pool = exact if exact else [
        item for item in candidates
        if item.get("therapeutic_flag") in (True, 1)
    ]

    # A unique exact preferred-name hit is sufficient; if several exact hits
    # exist, prefer a unique therapeutic small molecule among those hits.
    if len(pool) == 1:
        return {"status": "success", "molecule": pool[0], "selection": "exact_name" if exact else "unique_therapeutic"}

    if len(pool) > 1:
        small = [item for item in pool if item.get("molecule_type") == "Small molecule"]
        if len(small) == 1:
            return {"status": "success", "molecule": small[0], "selection": "unique_small_molecule"}
        return {
            "status": "ambiguous",
            "candidate_count": len(pool),
            "candidate_ids": [item.get("chembl_id") for item in pool],
            "message": "Multiple plausible ChEMBL molecules matched; no molecule was selected.",
        }

    # No exact or therapeutic match: do not fall back to arbitrary first result.
    return {
        "status": "not_found",
        "candidate_count": len(candidates),
        "message": "No sufficiently specific therapeutic ChEMBL molecule match was found.",
    }

def get_chembl_record(medicine_name):
    """
    Search for a medicine and build its ChEMBL
    pharmacology record.
    """

    search_result = search_molecule(
        medicine_name,
        limit=10
    )

    if search_result["status"] != "success":
        return search_result

    results = search_result.get(
        "results",
        []
    )

    if not results:
        return {
            "status": "not_found",
            "medicine_name": medicine_name
        }

    selection = select_molecule_candidate(
        search_result,
        requested_name=medicine_name,
    )

    if selection.get("status") != "success":
        return {
            "status": selection.get("status", "not_found"),
            "medicine_name": medicine_name,
            "candidate_count": selection.get("candidate_count", len(results)),
            "candidate_ids": selection.get("candidate_ids", []),
            "message": selection.get("message"),
        }

    selected = selection["molecule"]
    chembl_id = selected.get("chembl_id")

    if not chembl_id:
        return {
            "status": "error",
            "error": "missing_chembl_id",
            "message": "ChEMBL search result did not contain a molecule ID."
        }

    record = get_pharmacology_record(
        chembl_id
    )

    if record["status"] != "success":
        return record

    record["input_name"] = medicine_name

    return record