"""
Pharmacodynamics evidence layer.

This module retrieves explicit pharmacodynamic mechanism evidence
from ChEMBL and resolves the corresponding targets.

Design principles:
- Preserve every explicit mechanism returned by ChEMBL.
- Never infer mechanism from raw bioactivity.
- Never collapse multiple mechanisms into one.
- Preserve source provenance.
- Keep the core PD output concise.
- Target component and cross-reference dumps are intentionally
  excluded from the main output.
- Reuse already-resolved ChEMBL molecule information when supplied.
- Cache mechanism/target retrieval during the current process to avoid
  repeated ChEMBL network calls.
- Target-resolution failure must not invalidate successfully retrieved
  mechanism evidence.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

from APIs.chembl import (
    search_molecule,
    select_molecule_candidate,
    get_mechanisms,
    get_target,
)


SOURCE = "ChEMBL"
SOURCE_PRIORITY = 3
EVIDENCE_TYPE = "curated"

# ---------------------------------------------------------------------
# In-process caches
# ---------------------------------------------------------------------

_SEARCH_CACHE = {}
_MECHANISM_CACHE = {}
_TARGET_CACHE = {}


# ---------------------------------------------------------------------
# Standard no-evidence response
# ---------------------------------------------------------------------

def _no_evidence(
    medicine_name=None,
    chembl_id=None,
    message=None,
):
    """
    Standard no-evidence response.
    """

    return {
        "status": "no_evidence",
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "medicine_name": medicine_name,
        "chembl_id": chembl_id,
        "mechanism_count": 0,
        "mechanisms": [],
        "targets": [],
        "message": message
        or "No explicit ChEMBL pharmacodynamic mechanism evidence found.",
    }


# ---------------------------------------------------------------------
# Molecule selection
# ---------------------------------------------------------------------

def _select_therapeutic_molecule(search_result, requested_name=None):
    """Use the shared conservative ChEMBL candidate selector."""
    selection = select_molecule_candidate(
        search_result,
        requested_name=requested_name,
    )
    if selection.get("status") != "success":
        return None
    return selection.get("molecule")


# ---------------------------------------------------------------------
# Target resolution
# ---------------------------------------------------------------------

def _resolve_target(target_chembl_id):
    """
    Resolve the core target information required for PD.

    Target results are cached for the current process.

    A failed target lookup is represented explicitly as no_evidence.
    It does not cause the parent mechanism evidence to be discarded.
    """

    if not target_chembl_id:
        return {
            "status": "no_evidence",
            "target_chembl_id": None,
            "preferred_name": None,
            "target_type": None,
            "organism": None,
            "tax_id": None,
        }

    if target_chembl_id in _TARGET_CACHE:
        return _TARGET_CACHE[target_chembl_id]

    try:
        result = get_target(
            target_chembl_id
        )
    except Exception:
        result = None

    if not isinstance(result, dict):
        resolved = {
            "status": "no_evidence",
            "target_chembl_id": target_chembl_id,
            "preferred_name": None,
            "target_type": None,
            "organism": None,
            "tax_id": None,
        }

        _TARGET_CACHE[target_chembl_id] = resolved
        return resolved

    if result.get("status") != "success":
        resolved = {
            "status": "no_evidence",
            "target_chembl_id": target_chembl_id,
            "preferred_name": None,
            "target_type": None,
            "organism": None,
            "tax_id": None,
        }

        _TARGET_CACHE[target_chembl_id] = resolved
        return resolved

    resolved = {
        "status": "success",
        "target_chembl_id": result.get(
            "target_chembl_id",
            target_chembl_id,
        ),
        "preferred_name": result.get(
            "preferred_name"
        ),
        "target_type": result.get(
            "target_type"
        ),
        "organism": result.get(
            "organism"
        ),
        "tax_id": result.get(
            "tax_id"
        ),
    }

    _TARGET_CACHE[target_chembl_id] = resolved

    return resolved


# ---------------------------------------------------------------------
# Mechanism record construction
# ---------------------------------------------------------------------

def _build_mechanism_record(
    mechanism,
    target=None,
):
    """
    Convert one explicit ChEMBL mechanism into a concise
    pharmacodynamic evidence record.
    """

    if not isinstance(mechanism, dict):
        return None

    target_chembl_id = mechanism.get(
        "target_chembl_id"
    )

    if target is None:
        target = _resolve_target(
            target_chembl_id
        )

    return {
        "mechanism_of_action": mechanism.get(
            "mechanism_of_action"
        ),
        "action_type": mechanism.get(
            "action_type"
        ),
        "molecule_chembl_id": mechanism.get(
            "molecule_chembl_id"
        ),
        "target": target,
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
    }


# ---------------------------------------------------------------------
# Target collection
# ---------------------------------------------------------------------

def _collect_unique_successful_targets(
    mechanisms,
    resolved_targets,
):
    """
    Build the concise top-level target list.

    Only successfully resolved targets are promoted to the top-level
    targets collection.

    Failed target lookups remain attached to their individual
    mechanism records as explicit no_evidence.
    """

    targets = []
    seen = set()

    for mechanism, target in zip(
        mechanisms,
        resolved_targets,
    ):
        if not isinstance(target, dict):
            continue

        if target.get("status") != "success":
            continue

        target_id = target.get(
            "target_chembl_id"
        )

        if not target_id:
            continue

        if target_id in seen:
            continue

        seen.add(target_id)

        targets.append({
            "target_chembl_id": target_id,
            "preferred_name": target.get(
                "preferred_name"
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
            "status": "success",
        })

    return targets


# ---------------------------------------------------------------------
# PD retrieval by ChEMBL ID
# ---------------------------------------------------------------------

def get_pharmacodynamics_by_chembl_id(
    chembl_id
):
    """
    Retrieve explicit pharmacodynamic mechanisms for a ChEMBL molecule.

    Mechanism retrieval is cached during the current process.

    Target resolution is performed independently for each mechanism.
    A target-resolution failure does not invalidate the mechanism
    evidence itself.
    """

    if not chembl_id:
        return {
            "status": "error",
            "source": SOURCE,
            "source_priority": SOURCE_PRIORITY,
            "evidence_type": EVIDENCE_TYPE,
            "chembl_id": None,
            "mechanism_count": 0,
            "mechanisms": [],
            "targets": [],
            "message": (
                "ChEMBL molecule ID is required."
            ),
        }

    if chembl_id in _MECHANISM_CACHE:
        result = _MECHANISM_CACHE[
            chembl_id
        ]
    else:
        try:
            result = get_mechanisms(
                chembl_id
            )
        except Exception as exc:
            result = {
                "status": "error",
                "message": str(exc),
                "mechanisms": [],
            }

        _MECHANISM_CACHE[
            chembl_id
        ] = result

    if not isinstance(result, dict):
        return _no_evidence(
            chembl_id=chembl_id,
            message=(
                "ChEMBL mechanism retrieval "
                "returned no usable result."
            ),
        )

    if result.get("status") != "success":
        return _no_evidence(
            chembl_id=chembl_id,
            message=result.get(
                "message",
                "ChEMBL mechanism retrieval failed.",
            ),
        )

    mechanisms = result.get(
        "mechanisms",
        [],
    )

    if (
        not isinstance(
            mechanisms,
            list,
        )
        or not mechanisms
    ):
        return _no_evidence(
            chembl_id=chembl_id,
            message=(
                "No explicit ChEMBL mechanism "
                "records were returned."
            ),
        )

    # -------------------------------------------------------------
    # Resolve all unique targets concurrently.
    # -------------------------------------------------------------

    target_ids = []

    for mechanism in mechanisms:
        if not isinstance(mechanism, dict):
            continue

        target_id = mechanism.get(
            "target_chembl_id"
        )

        if target_id and target_id not in target_ids:
            target_ids.append(target_id)

    resolved_target_map = {}

    if target_ids:
        max_workers = min(
            4,
            len(target_ids),
        )

        with ThreadPoolExecutor(
            max_workers=max_workers
        ) as executor:

            future_map = {
                executor.submit(
                    _resolve_target,
                    target_id,
                ): target_id
                for target_id in target_ids
            }

            for future in as_completed(
                future_map
            ):
                target_id = future_map[future]

                try:
                    resolved_target_map[
                        target_id
                    ] = future.result()
                except Exception:
                    resolved_target_map[
                        target_id
                    ] = {
                        "status": "no_evidence",
                        "target_chembl_id": target_id,
                        "preferred_name": None,
                        "target_type": None,
                        "organism": None,
                        "tax_id": None,
                    }

    # -------------------------------------------------------------
    # Build mechanism records.
    # -------------------------------------------------------------

    records = []
    resolved_targets_in_order = []

    for mechanism in mechanisms:
        if not isinstance(mechanism, dict):
            continue

        target_id = mechanism.get(
            "target_chembl_id"
        )

        target = resolved_target_map.get(
            target_id
        )

        if target is None:
            target = {
                "status": "no_evidence",
                "target_chembl_id": target_id,
                "preferred_name": None,
                "target_type": None,
                "organism": None,
                "tax_id": None,
            }

        record = _build_mechanism_record(
            mechanism,
            target=target,
        )

        if record is not None:
            records.append(record)
            resolved_targets_in_order.append(
                target
            )

    if not records:
        return _no_evidence(
            chembl_id=chembl_id,
            message=(
                "No usable ChEMBL mechanism "
                "records were returned."
            ),
        )

    # -------------------------------------------------------------
    # Build top-level successful target collection.
    # -------------------------------------------------------------

    targets = _collect_unique_successful_targets(
        mechanisms=mechanisms,
        resolved_targets=resolved_targets_in_order,
    )

    return {
        "status": "success",
        "source": SOURCE,
        "source_priority": SOURCE_PRIORITY,
        "evidence_type": EVIDENCE_TYPE,
        "chembl_id": chembl_id,
        "mechanism_count": len(records),
        "mechanisms": records,
        "targets": targets,
    }


# ---------------------------------------------------------------------
# PD retrieval using an already-resolved molecule
# ---------------------------------------------------------------------

def get_pharmacodynamics_from_molecule(
    medicine_name,
    molecule,
):
    """
    Retrieve PD evidence using an already-resolved ChEMBL molecule.

    This avoids another search_molecule() call when the aggregator
    has already resolved the medicine through ChEMBL.
    """

    if not molecule:
        return _no_evidence(
            medicine_name=medicine_name,
            message=(
                "No resolved ChEMBL molecule was supplied."
            ),
        )

    if not isinstance(
        molecule,
        dict,
    ):
        return _no_evidence(
            medicine_name=medicine_name,
            message=(
                "Resolved ChEMBL molecule "
                "has an invalid structure."
            ),
        )

    chembl_id = molecule.get(
        "chembl_id"
    )

    if not chembl_id:
        return _no_evidence(
            medicine_name=medicine_name,
            message=(
                "Selected ChEMBL molecule "
                "has no ChEMBL ID."
            ),
        )

    pd = get_pharmacodynamics_by_chembl_id(
        chembl_id
    )

    pd["medicine_name"] = medicine_name

    pd["molecule"] = {
        "chembl_id": chembl_id,
        "preferred_name": molecule.get(
            "preferred_name"
        ),
        "molecule_type": molecule.get(
            "molecule_type"
        ),
        "max_phase": molecule.get(
            "max_phase"
        ),
        "therapeutic_flag": molecule.get(
            "therapeutic_flag"
        ),
    }

    return pd


# ---------------------------------------------------------------------
# PD retrieval by medicine name
# ---------------------------------------------------------------------

def get_pharmacodynamics(
    medicine_name
):
    """
    Resolve a medicine name to its therapeutic ChEMBL molecule and
    retrieve explicit pharmacodynamic mechanism evidence.

    Raw bioactivity records are never used to infer PD.
    """

    if not medicine_name:
        return {
            "status": "error",
            "source": SOURCE,
            "source_priority": SOURCE_PRIORITY,
            "evidence_type": EVIDENCE_TYPE,
            "medicine_name": None,
            "mechanism_count": 0,
            "mechanisms": [],
            "targets": [],
            "message": (
                "Medicine name is required."
            ),
        }

    cache_key = str(
        medicine_name
    ).strip().lower()

    if cache_key in _SEARCH_CACHE:
        search_result = _SEARCH_CACHE[
            cache_key
        ]
    else:
        try:
            search_result = search_molecule(
                medicine_name
            )
        except Exception as exc:
            search_result = {
                "status": "error",
                "message": str(exc),
                "results": [],
            }

        _SEARCH_CACHE[
            cache_key
        ] = search_result

    if not isinstance(
        search_result,
        dict,
    ):
        return _no_evidence(
            medicine_name=medicine_name,
            message=(
                "ChEMBL molecule search "
                "returned no usable result."
            ),
        )

    if search_result.get(
        "status"
    ) != "success":
        return _no_evidence(
            medicine_name=medicine_name,
            message=search_result.get(
                "message",
                "ChEMBL molecule search failed.",
            ),
        )

    molecule = _select_therapeutic_molecule(
        search_result,
        requested_name=medicine_name,
    )

    if not molecule:
        return _no_evidence(
            medicine_name=medicine_name,
            message=(
                "No therapeutic ChEMBL "
                "molecule was identified."
            ),
        )

    return get_pharmacodynamics_from_molecule(
        medicine_name,
        molecule,
    )


# ---------------------------------------------------------------------
# Public exports
# ---------------------------------------------------------------------

__all__ = [
    "SOURCE",
    "SOURCE_PRIORITY",
    "EVIDENCE_TYPE",
    "get_pharmacodynamics",
    "get_pharmacodynamics_by_chembl_id",
    "get_pharmacodynamics_from_molecule",
]