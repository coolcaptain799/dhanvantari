"""Molecule-centred identity resolution for DDI interaction partners.

RxNorm remains the terminology resolver. PubChem supplies name-level candidate
validation and a structure identifier; ChEMBL provides an independent structure
record. Structural agreement is reported separately from name normalization.
"""

from engine.normalizer import normalize_medicine
from engine.ddi_entity_classifier import classify_ddi_entity
from APIs.pubchem import get_pubchem_record
from APIs.chembl import search_molecule, select_molecule_candidate, get_molecule


def _normalize_inchikey(value):
    """Return a normalized, syntactically valid full InChIKey or None."""
    import re

    if not isinstance(value, str):
        return None
    normalized = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{14}-[A-Z]{10}-[A-Z]", normalized):
        return None
    return normalized


def _compare_inchikey_layers(pubchem_key, chembl_key):
    """Compare InChIKey connectivity and remaining layers conservatively.

    The first 14-character block encodes molecular connectivity. Differences
    in later blocks can reflect stereochemical, isotopic, protonation/charge,
    or other non-connectivity layers; they must not automatically be called a
    connectivity mismatch or an exact structural match.
    """
    pubchem_key = _normalize_inchikey(pubchem_key)
    chembl_key = _normalize_inchikey(chembl_key)

    if not pubchem_key or not chembl_key:
        return {
            "status": "inconclusive",
            "method": "inchikey_layer_comparison",
            "reason": "Both sources must provide syntactically valid full InChIKeys.",
        }

    pubchem_connectivity = pubchem_key.split("-")[0]
    chembl_connectivity = chembl_key.split("-")[0]

    if pubchem_key == chembl_key:
        return {
            "status": "matched",
            "method": "full_inchikey_exact_match",
            "pubchem_inchikey": pubchem_key,
            "chembl_inchikey": chembl_key,
            "connectivity_match": True,
            "full_inchikey_match": True,
            "identity_verified": True,
        }

    if pubchem_connectivity != chembl_connectivity:
        return {
            "status": "mismatch",
            "method": "inchikey_connectivity_block_comparison",
            "pubchem_inchikey": pubchem_key,
            "chembl_inchikey": chembl_key,
            "pubchem_connectivity_block": pubchem_connectivity,
            "chembl_connectivity_block": chembl_connectivity,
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
            "differences require further standardization before identity can "
            "be confirmed."
        ),
    }


def assess_ddi_molecular_identity(pubchem_result, chembl_molecule):
    """Compare PubChem and ChEMBL InChIKeys without overcalling layer changes."""
    if not isinstance(pubchem_result, dict):
        return {
            "status": "inconclusive",
            "method": "inchikey_layer_comparison",
            "reason": "PubChem identity evidence is unavailable.",
        }

    if pubchem_result.get("identity_status") != "validated_name_match":
        return {
            "status": "inconclusive",
            "method": "inchikey_layer_comparison",
            "reason": "PubChem candidate has no validated name-level identity.",
        }

    pubchem_key = pubchem_result.get("inchikey")
    if not pubchem_key:
        properties = pubchem_result.get("properties")
        if isinstance(properties, dict):
            pubchem_key = properties.get("InChIKey")

    chembl_key = (
        chembl_molecule.get("standard_inchi_key")
        if isinstance(chembl_molecule, dict)
        and chembl_molecule.get("status") == "success"
        else None
    )

    return _compare_inchikey_layers(pubchem_key, chembl_key)


def _retrieve_chembl_molecule(medicine_name):
    """Retrieve only the selected ChEMBL molecule structure, not full PD data."""
    search_result = search_molecule(medicine_name, limit=10)
    if not isinstance(search_result, dict) or search_result.get("status") != "success":
        return {
            "status": (search_result or {}).get("status", "error")
            if isinstance(search_result, dict) else "error",
            "message": (search_result or {}).get("message", "ChEMBL search failed.")
            if isinstance(search_result, dict) else "ChEMBL search failed.",
        }

    selection = select_molecule_candidate(
        search_result,
        requested_name=medicine_name,
    )
    if not isinstance(selection, dict) or selection.get("status") != "success":
        return selection if isinstance(selection, dict) else {
            "status": "inconclusive",
            "message": "ChEMBL candidate selection was unavailable.",
        }

    selected = selection.get("molecule") or {}
    chembl_id = selected.get("chembl_id")
    if not chembl_id:
        return {
            "status": "inconclusive",
            "message": "Selected ChEMBL candidate has no molecule identifier.",
        }

    return get_molecule(chembl_id)


def _build_molecular_identity(pubchem_result, medicine_name):
    """Run independent ChEMBL structure comparison only for validated PubChem names."""
    if (
        not isinstance(pubchem_result, dict)
        or pubchem_result.get("identity_status") != "validated_name_match"
    ):
        return {
            "status": "inconclusive",
            "method": "full_inchikey_exact_match",
            "reason": "PubChem name-level identity was not validated.",
            "chembl": {"status": "not_requested"},
        }

    pubchem_key = pubchem_result.get("inchikey")
    if not pubchem_key:
        properties = pubchem_result.get("properties")
        if isinstance(properties, dict):
            pubchem_key = properties.get("InChIKey")
    if not pubchem_key:
        return {
            "status": "inconclusive",
            "method": "full_inchikey_exact_match",
            "reason": "Validated PubChem candidate did not provide an InChIKey.",
            "chembl": {"status": "not_requested"},
        }

    try:
        chembl_molecule = _retrieve_chembl_molecule(medicine_name)
    except Exception as exc:
        print(f"[Dhanvantari] ChEMBL identity retrieval failed: {type(exc).__name__}")
        chembl_molecule = {
            "status": "error",
            "message": "ChEMBL identity retrieval failed; provider diagnostics were withheld.",
        }

    assessment = assess_ddi_molecular_identity(
        pubchem_result,
        chembl_molecule,
    )
    assessment["chembl"] = {
        "status": chembl_molecule.get("status", "unknown")
        if isinstance(chembl_molecule, dict) else "error",
        "chembl_id": chembl_molecule.get("chembl_id")
        if isinstance(chembl_molecule, dict) else None,
        "standard_inchi_key": chembl_molecule.get("standard_inchi_key")
        if isinstance(chembl_molecule, dict) else None,
    }
    return assessment


def resolve_ddi_identity(medicine_name):
    """Resolve a DDI interaction partner while retaining structural uncertainty."""
    if not isinstance(medicine_name, str) or not medicine_name.strip():
        return {
            "status": "error",
            "input_name": medicine_name,
            "message": "Medicine name cannot be empty.",
        }

    medicine_name = medicine_name.strip()

    # Do not resolve a combination term as though it were one molecule.
    # The combination resolver must split it and resolve each component
    # independently; class/exposure entities are not molecular identities.
    entity = classify_ddi_entity(medicine_name)
    entity_type = entity.get("entity_type") if isinstance(entity, dict) else None
    if entity_type != "single_drug":
        return {
            "status": "requires_component_resolution" if entity_type == "combination" else "not_a_single_drug",
            "input_name": medicine_name,
            "entity_type": entity_type or "unknown",
            "components": entity.get("components", []) if isinstance(entity, dict) else [],
            "resolved_by": None,
            "ddi_identity_eligible": False,
            "message": (
                "Combination interaction terms must be resolved component by component."
                if entity_type == "combination"
                else "This interaction term is not a single molecular drug identity."
            ),
        }

    try:
        rxnorm_result = normalize_medicine(medicine_name)
    except Exception as exc:
        print(f"[Dhanvantari] RxNorm DDI identity lookup failed: {type(exc).__name__}")
        rxnorm_result = {
            "status": "error",
            "input_name": medicine_name,
            "message": "RxNorm identity lookup failed; provider diagnostics were withheld.",
        }

    try:
        pubchem_result = get_pubchem_record(
            medicine_name,
            expected_rxnorm_id=(
                rxnorm_result.get("rxnorm_id")
                if isinstance(rxnorm_result, dict) else None
            ),
        )
    except Exception as exc:
        print(f"[Dhanvantari] PubChem DDI identity lookup failed: {type(exc).__name__}")
        pubchem_result = {
            "status": "error",
            "identity_status": "unverified",
            "input_name": medicine_name,
            "message": "PubChem identity lookup failed; provider diagnostics were withheld.",
        }

    molecular_identity = _build_molecular_identity(
        pubchem_result,
        medicine_name,
    )

    base = {
        "input_name": medicine_name,
        "rxnorm": rxnorm_result,
        "pubchem": pubchem_result,
        "molecular_identity": molecular_identity,
    }

    # A structural conflict overrides a name-level resolution for DDI use.
    if molecular_identity.get("status") == "mismatch":
        return {
            **base,
            "status": "identity_conflict",
            "resolved_by": None,
            "ddi_identity_eligible": False,
            "message": "PubChem and ChEMBL structures conflict; do not associate DDI evidence with this identity.",
        }

    if isinstance(rxnorm_result, dict) and rxnorm_result.get("status") == "success":
        return {
            **base,
            "status": "resolved",
            "resolved_by": "RxNorm",
            "ddi_identity_eligible": True,
        }

    if (
        isinstance(pubchem_result, dict)
        and pubchem_result.get("identity_status") == "validated_name_match"
        and pubchem_result.get("cid") is not None
    ):
        return {
            **base,
            "status": "resolved",
            "resolved_by": "PubChem",
            "ddi_identity_eligible": True,
        }

    return {
        **base,
        "status": "unresolved",
        "resolved_by": None,
        "ddi_identity_eligible": False,
    }


__all__ = [
    "resolve_ddi_identity",
    "assess_ddi_molecular_identity",
]