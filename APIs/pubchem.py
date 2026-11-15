"""
PubChem API module

Purpose:
- Search PubChem using a medicine name.
- Retrieve PubChem Compound IDs (CID).
- Retrieve PubChem synonyms.
- Retrieve chemical identity and selected physicochemical descriptors.
- Retrieve PubChem PUG-View records for ADME evidence.
- Keep PubChem information separate from RxNorm identity.

Official sources:
PubChem PUG REST
PubChem PUG-View
"""

import urllib.request
import urllib.parse
import json

from APIs.provider_errors import safe_exception_message


PUBCHEM_BASE_URL = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
)


# PubChem PUG REST property names requested by this module.
# XLogP and TPSA are computed descriptors; hydrogen-bond counts and
# rotatable-bond count are structure-derived descriptors.
PUBCHEM_PROPERTY_FIELDS = (
    "MolecularFormula,"
    "MolecularWeight,"
    "IUPACName,"
    "CanonicalSMILES,"
    "IsomericSMILES,"
    "InChI,"
    "InChIKey,"
    "XLogP,"
    "TPSA,"
    "HBondDonorCount,"
    "HBondAcceptorCount,"
    "RotatableBondCount"
)


def _get_json(url):
    """Request JSON from PubChem; never leak URL or transport exception text."""
    try:
        response = urllib.request.urlopen(url, timeout=15)
        payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("invalid response")
        return payload
    except Exception as exc:
        raise RuntimeError(safe_exception_message("PubChem", exc)) from None


def _get_text(url):
    """Retrieve a text payload such as an SDF structure record."""
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise RuntimeError(safe_exception_message("PubChem", exc)) from None


def get_structure_by_cid(cid, prefer_3d=True):
    """Retrieve PubChem SDF and explicitly label returned dimensionality.

    A 2D fallback is never represented as a 3D conformer. Only positive
    integer CIDs are accepted so arbitrary URL fragments cannot be injected.
    """
    try:
        normalized_cid = int(cid)
        if normalized_cid <= 0 or str(normalized_cid) != str(cid).strip():
            raise ValueError
    except (TypeError, ValueError):
        return {"status": "error", "source": "PubChem PUG REST",
                "message": "PubChem CID must be a positive integer."}

    requested_types = ("3d", "2d") if prefer_3d else ("2d",)
    errors = []
    for record_type in requested_types:
        url = (f"{PUBCHEM_BASE_URL}/compound/cid/{normalized_cid}/record/SDF"
               f"?record_type={record_type}")
        try:
            sdf = _get_text(url)
            if not sdf.strip() or "$$$$" not in sdf:
                raise ValueError("PubChem returned an empty or invalid SDF record.")
            return {
                "status": "success", "source": "PubChem PUG REST",
                "cid": normalized_cid, "format": "SDF",
                "dimensionality": record_type,
                "requested_dimensionality": "3d" if prefer_3d else "2d",
                "fallback_used": record_type != ("3d" if prefer_3d else "2d"),
                "record": sdf, "content_type": "chemical/x-mdl-sdfile",
                "url": url,
            }
        except Exception as exc:
            errors.append({"record_type": record_type, "message": safe_exception_message("PubChem", exc)})

    return {"status": "not_available", "source": "PubChem PUG REST",
            "cid": normalized_cid,
            "requested_dimensionality": "3d" if prefer_3d else "2d",
            "dimensionality": None, "record": None, "errors": errors}


def get_pug_view_record_by_cid(cid):
    """
    Retrieve the complete PubChem PUG-View record
    for a Compound ID.

    PUG-View contains curated annotation sections
    such as:
    - Absorption
    - Distribution
    - Metabolism
    - Elimination
    - Pharmacokinetics
    - Toxicity
    - Mechanism of Action

    Returns the raw PubChem PUG-View Record.
    """

    try:

        url = (
            "https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/"
            + str(cid)
            + "/JSON"
        )

        result = _get_json(url)

        return {
            "status": "success",
            "source": "PubChem PUG-View",
            "cid": cid,
            "record": result.get(
                "Record",
                {}
            )
        }

    except Exception as e:

        return {
            "status": "error",
            "source": "PubChem PUG-View",
            "cid": cid,
            "message": safe_exception_message("PubChem", e)
        }


def get_cids_by_name(medicine_name):
    """
    Search PubChem using a medicine/chemical name.

    Returns a list of PubChem Compound IDs.
    """

    try:

        medicine_name = medicine_name.strip()

        if not medicine_name:
            return {
                "status": "error",
                "message": "Medicine name cannot be empty."
            }

        encoded_name = urllib.parse.quote(
            medicine_name,
            safe=""
        )

        url = (
            PUBCHEM_BASE_URL
            + "/compound/name/"
            + encoded_name
            + "/cids/JSON"
        )

        result = _get_json(url)

        identifier_list = result.get(
            "IdentifierList",
            {}
        )

        cids = identifier_list.get(
            "CID",
            []
        )

        return {
            "status": "success",
            "input_name": medicine_name,
            "cids": cids
        }

    except Exception as e:

        return {
            "status": "error",
            "message": safe_exception_message("PubChem", e)
        }


def get_first_cid(medicine_name):
    """
    Return the first PubChem CID found for a medicine name.

    This is a convenience function.

    Important:
    A chemical name can potentially map to multiple
    PubChem compounds, so the full CID list should
    be preserved when building the final identity resolver.
    """

    result = get_cids_by_name(
        medicine_name
    )

    if result.get("status") != "success":
        return None

    cids = result.get(
        "cids",
        []
    )

    if not cids:
        return None

    return cids[0]


def get_synonyms_by_cid(cid):
    """
    Retrieve PubChem synonyms for a Compound ID.
    """

    try:

        url = (
            PUBCHEM_BASE_URL
            + "/compound/cid/"
            + str(cid)
            + "/synonyms/JSON"
        )

        result = _get_json(url)

        information_list = result.get(
            "InformationList",
            {}
        )

        information = information_list.get(
            "Information",
            []
        )

        if not information:
            return {
                "status": "success",
                "cid": cid,
                "synonyms": []
            }

        synonyms = information[0].get(
            "Synonym",
            []
        )

        return {
            "status": "success",
            "cid": cid,
            "synonyms": synonyms
        }

    except Exception as e:

        return {
            "status": "error",
            "message": safe_exception_message("PubChem", e)
        }


def get_properties_by_cid(cid):
    """
    Retrieve chemical identity properties and selected
    physicochemical descriptors from PubChem.

    XLogP and TPSA are computed descriptors. Hydrogen-bond
    donor/acceptor counts and rotatable-bond count are
    structure-derived descriptors. None of these values
    should be represented as experimental measurements.
    """

    try:

        url = (
            PUBCHEM_BASE_URL
            + "/compound/cid/"
            + str(cid)
            + "/property/"
            + PUBCHEM_PROPERTY_FIELDS
            + "/JSON"
        )

        result = _get_json(url)

        property_table = result.get(
            "PropertyTable",
            {}
        )

        properties_list = property_table.get(
            "Properties",
            []
        )

        if not properties_list:
            return {
                "status": "success",
                "cid": cid,
                "properties": {}
            }

        return {
            "status": "success",
            "cid": cid,
            "properties": properties_list[0]
        }

    except Exception as e:

        return {
            "status": "error",
            "message": safe_exception_message("PubChem", e)
        }


def _normalize_identity_name(value):
    """Normalize a name conservatively for exact synonym comparison."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.casefold().split())


def get_pubchem_record(medicine_name, expected_rxnorm_id=None):
    """Retrieve PubChem data only after conservative candidate validation.

    A unique case-insensitive exact synonym match is recorded as name-level
    identity evidence. It is not represented as an independently verified
    RxNorm-to-PubChem cross-reference. Retrieval completeness is reported
    separately from identity status.
    """
    if not isinstance(medicine_name, str) or not medicine_name.strip():
        return {
            "status": "error",
            "identity_status": "unverified",
            "message": "Medicine name cannot be empty.",
            "input_name": medicine_name,
        }

    cid_result = get_cids_by_name(medicine_name)
    if cid_result.get("status") != "success":
        return {
            **cid_result,
            "identity_status": "unverified",
            "identity_evidence": {"method": "name_search", "status": "not_assessed"},
        }

    cids = list(dict.fromkeys(cid_result.get("cids") or []))
    if not cids:
        return {
            "status": "not_found",
            "identity_status": "unverified",
            "message": "Medicine not found in PubChem.",
            "input_name": medicine_name,
            "all_matching_cids": [],
        }

    target = _normalize_identity_name(medicine_name)
    candidate_checks = []
    exact_candidates = []
    synonym_errors = []

    # Inspect every candidate's synonyms; never trust PubChem's first result.
    for candidate_cid in cids:
        synonym_result = get_synonyms_by_cid(candidate_cid)
        synonyms = synonym_result.get("synonyms", []) if synonym_result.get("status") == "success" else []
        matches = [s for s in synonyms if _normalize_identity_name(s) == target]
        candidate_checks.append({
            "cid": candidate_cid,
            "synonyms_status": synonym_result.get("status", "unknown"),
            "exact_name_matches": matches,
        })
        if matches:
            exact_candidates.append((candidate_cid, synonym_result, matches))
        elif synonym_result.get("status") != "success":
            synonym_errors.append({"cid": candidate_cid, "message": synonym_result.get("message", "Synonym retrieval failed.")})

    evidence_status = (
        "ambiguous" if len(exact_candidates) > 1
        else "inconclusive" if len(exact_candidates) == 1 and synonym_errors
        else "matched" if len(exact_candidates) == 1
        else "not_confirmed"
    )
    evidence = {
        "method": "case_insensitive_exact_synonym",
        "status": evidence_status,
        "candidate_checks": candidate_checks,
        "expected_rxnorm_id": str(expected_rxnorm_id) if expected_rxnorm_id is not None else None,
        "rxnorm_cross_reference_verified": False,
        "limitation": (
            "Exact synonym correspondence is name-level candidate evidence; "
            "it is not independent structural confirmation or proof of an "
            "RxNorm-PubChem cross-reference."
        ),
    }

    if len(exact_candidates) > 1:
        return {
            "status": "partial_success",
            "source": "PubChem",
            "input_name": medicine_name,
            "cid": None,
            "all_matching_cids": cids,
            "synonyms": [],
            "properties": {},
            "synonyms_status": "ambiguous",
            "properties_status": "not_requested",
            "identity_status": "ambiguous",
            "identity_evidence": evidence,
        }

    # A single exact candidate cannot be validated when another candidate's
    # synonym record could not be inspected. The unseen candidate may also
    # match, so retain candidate details for audit but do not expose a trusted
    # CID or retrieve structure/descriptors from the selected candidate.
    if len(exact_candidates) == 1 and synonym_errors:
        candidate_cid, _, exact_matches = exact_candidates[0]
        return {
            "status": "partial_success",
            "source": "PubChem",
            "input_name": medicine_name,
            "cid": None,
            "candidate_cid": candidate_cid,
            "candidate_exact_matches": exact_matches,
            "candidate_cids": cids,
            "all_matching_cids": cids,
            "synonyms": [],
            "properties": {},
            "synonyms_status": "inconclusive",
            "properties_status": "not_requested",
            "identity_status": "inconclusive",
            "identity_evidence": evidence,
            "synonym_errors": synonym_errors,
        }

    if not exact_candidates:
        return {
            "status": "partial_success" if synonym_errors else "not_found",
            "source": "PubChem",
            "input_name": medicine_name,
            # Candidate IDs are audit evidence only; no primary CID is assigned.
            "cid": None,
            "candidate_cid": cids[0] if len(cids) == 1 else None,
            "candidate_cids": cids,
            "all_matching_cids": cids,
            "synonyms": [],
            "properties": {},
            "synonyms_status": "error" if synonym_errors else "success",
            "properties_status": "not_requested",
            "identity_status": "unverified",
            "identity_evidence": evidence,
            "synonyms_error": synonym_errors[0]["message"] if synonym_errors else "No exact synonym correspondence was found.",
        }

    cid, synonym_result, exact_matches = exact_candidates[0]
    property_result = get_properties_by_cid(cid)
    # Only retrieve coordinates after the PubChem name candidate is validated.
    structure_result = get_structure_by_cid(cid, prefer_3d=True)
    properties_ok = property_result.get("status") == "success"
    synonyms_ok = synonym_result.get("status") == "success"
    properties = property_result.get("properties") or {}
    result = {
        "status": "success" if synonyms_ok and properties_ok else "partial_success",
        "source": "PubChem",
        "input_name": medicine_name,
        "cid": cid,
        "all_matching_cids": cids,
        "synonyms": synonym_result.get("synonyms", []),
        "properties": properties,
        "structure": structure_result,
        "structure_status": structure_result.get("status", "unknown"),
        "synonyms_status": synonym_result.get("status", "unknown"),
        "properties_status": property_result.get("status", "unknown"),
        "identity_status": "validated_name_match",
        "identity_evidence": {**evidence, "status": "matched", "selected_cid": cid, "exact_matches": exact_matches},
    }

    property_field_map = {
        "molecular_formula": ("MolecularFormula",),
        "molecular_weight": ("MolecularWeight",),
        "chemical_name": ("IUPACName",),
        "canonical_smiles": ("CanonicalSMILES", "ConnectivitySMILES"),
        "isomeric_smiles": ("IsomericSMILES", "SMILES"),
        "inchi": ("InChI",),
        "inchikey": ("InChIKey",),
        "xlogp": ("XLogP",),
        "topological_polar_surface_area": ("TPSA",),
        "hydrogen_bond_donor_count": ("HBondDonorCount",),
        "hydrogen_bond_acceptor_count": ("HBondAcceptorCount",),
        "rotatable_bond_count": ("RotatableBondCount",),
    }
    for output_key, source_keys in property_field_map.items():
        for source_key in source_keys:
            if properties.get(source_key) is not None:
                result[output_key] = properties[source_key]
                break

    result["descriptor_metadata"] = {
        "xlogp": {"source": "PubChem PUG REST", "source_field": "XLogP", "method_type": "computed_descriptor"},
        "topological_polar_surface_area": {"source": "PubChem PUG REST", "source_field": "TPSA", "method_type": "computed_descriptor"},
        "hydrogen_bond_donor_count": {"source": "PubChem PUG REST", "source_field": "HBondDonorCount", "method_type": "structure_derived_descriptor"},
        "hydrogen_bond_acceptor_count": {"source": "PubChem PUG REST", "source_field": "HBondAcceptorCount", "method_type": "structure_derived_descriptor"},
        "rotatable_bond_count": {"source": "PubChem PUG REST", "source_field": "RotatableBondCount", "method_type": "structure_derived_descriptor"},
    }
    if not synonyms_ok:
        result["synonyms_error"] = synonym_result.get("message", "Synonym retrieval failed.")
    if not properties_ok:
        result["properties_error"] = property_result.get("message", "Property retrieval failed.")
    return result