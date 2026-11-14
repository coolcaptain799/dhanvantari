import csv
import math
import re
from copy import deepcopy
from pathlib import Path

from rdkit import Chem
from rdkit.Chem.MolStandardize import rdMolStandardize


DATASET_NAME = (
    "Experimental n-octanol/water Partition/Distribution "
    "Coefficients Database"
)
DATASET_DOI = "10.5281/zenodo.13208946"
DATASET_LICENSE = "CC BY 4.0"
DATASET_SOURCE = "Bertsch et al., 2024"

DEFAULT_DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "reference_datasets"
    / "LOGD_DATABASE_AUG24.csv"
)

REQUIRED_COLUMNS = {
    "Name", "SMILES", "type", "pH", "logD",
    "ref logD", "method logD",
}


def _parse_optional_float(value, field_name):
    if value is None or not str(value).strip():
        return None
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Invalid numeric value for {field_name}: {value!r}"
        ) from exc
    if not math.isfinite(result):
        raise ValueError(
            f"Non-finite numeric value for {field_name}: {value!r}"
        )
    return result


def _normalize_name(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _canonicalize_smiles(smiles):
    """Return canonical isomeric SMILES, or None if invalid."""
    if not isinstance(smiles, str) or not smiles.strip():
        return None
    molecule = Chem.MolFromSmiles(smiles.strip())
    if molecule is None:
        return None
    return Chem.MolToSmiles(
        molecule, canonical=True, isomericSmiles=True
    )


def _standardize_smiles_for_review(smiles):
    """
    Generate a conservative comparison key for review only.

    This key must never be used to automatically transfer experimental
    LogD observations. Parent-fragment, charge and tautomer changes can
    alter the chemical form relevant to a measured LogD value.
    """
    if not isinstance(smiles, str) or not smiles.strip():
        return None

    molecule = Chem.MolFromSmiles(smiles.strip())
    if molecule is None:
        return None

    try:
        molecule = rdMolStandardize.Cleanup(molecule)
        molecule = rdMolStandardize.FragmentParent(molecule)
        molecule = rdMolStandardize.Uncharger().uncharge(molecule)
        molecule = rdMolStandardize.TautomerEnumerator().Canonicalize(
            molecule
        )
        return Chem.MolToSmiles(
            molecule, canonical=True, isomericSmiles=True
        )
    except Exception:
        # Failure to standardize must never block exact matching.
        return None


def _assess_observation(value, ph):
    """Apply preliminary screening without changing source values."""
    flags = []
    if math.isclose(value, ph, rel_tol=0.0, abs_tol=1e-9):
        flags.append({
            "flag": "logd_equals_ph",
            "severity": "review_required",
            "reason": (
                "LogD numerically equals pH. This is a screening "
                "signal requiring source verification, not proof "
                "of an erroneous measurement."
            ),
        })
    return {
        "quality_status": "review_required" if flags else "not_flagged",
        "quality_flags": flags,
    }


def load_experimental_logd_dataset(path=None):
    """Load independent experimental LogD observations from the CSV."""
    dataset_path = Path(path) if path else DEFAULT_DATASET_PATH
    if not dataset_path.is_file():
        raise FileNotFoundError(
            f"LogD dataset not found: {dataset_path}"
        )

    observations = []
    with dataset_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames:
            raise ValueError("LogD dataset has no CSV header.")

        missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                "Missing required columns: "
                + ", ".join(sorted(missing_columns))
            )

        for row_number, row in enumerate(reader, start=2):
            compound_name = (row.get("Name") or "").strip()
            if not compound_name:
                raise ValueError(
                    f"Missing compound name at CSV row {row_number}."
                )

            logd_value = _parse_optional_float(row.get("logD"), "logD")
            ph_value = _parse_optional_float(row.get("pH"), "pH")
            if logd_value is None or ph_value is None:
                raise ValueError(
                    f"Missing LogD or pH at CSV row {row_number}."
                )

            original_smiles = (
                (row.get("SMILES") or "").strip() or None
            )
            canonical_smiles = _canonicalize_smiles(original_smiles)
            if original_smiles and canonical_smiles is None:
                raise ValueError(
                    f"Invalid SMILES at CSV row {row_number}: "
                    f"{original_smiles}"
                )

            observation = {
                "value": logd_value,
                "unit": "dimensionless",
                "pH": ph_value,
                "method_type": (
                    (row.get("method logD") or "").strip() or None
                ),
                "evidence_type": "experimental",
                "source": DATASET_SOURCE,
                "source_dataset": DATASET_NAME,
                "source_doi": DATASET_DOI,
                "source_license": DATASET_LICENSE,
                "compound_name": compound_name,
                "smiles": original_smiles,
                "canonical_smiles": canonical_smiles,
                "source_type": (
                    (row.get("type") or "").strip() or None
                ),
                "pKa": _parse_optional_float(row.get("pKa"), "pKa"),
                "logPN": _parse_optional_float(
                    row.get("logPN"), "logPN"
                ),
                "logPI": _parse_optional_float(
                    row.get("logPI"), "logPI"
                ),
                "reference_raw": (
                    (row.get("ref logD") or "").strip() or None
                ),
                "raw_record": dict(row),
            }
            observation.update(_assess_observation(logd_value, ph_value))
            observations.append(observation)

    return observations


def _record_names(record):
    """Collect ingredient-level names and synonyms from DrugRecord."""
    identity = getattr(record, "identity", None)
    if not isinstance(identity, dict):
        return set()

    names = {
        identity.get("generic_name"),
        identity.get("preferred_name"),
    }
    synonyms = identity.get("synonyms")
    if isinstance(synonyms, list):
        names.update(synonyms)

    return {
        _normalize_name(name)
        for name in names
        if isinstance(name, str) and name.strip()
    }


def _is_active_ingredient(record):
    identity = getattr(record, "identity", None)
    if not isinstance(identity, dict):
        return False
    return (
        getattr(record, "profile_type", None) == "active_ingredient"
        and identity.get("identity_type") == "ingredient"
    )


def _observation_key(observation):
    """Stable key for preventing repeated imports of the same row."""
    return (
        observation.get("source_doi"),
        observation.get("compound_name"),
        observation.get("canonical_smiles"),
        observation.get("value"),
        observation.get("pH"),
        observation.get("method_type"),
        observation.get("reference_raw"),
    )


def attach_logd_observations(record, path=None):
    """
    Attach exact-identity experimental LogD observations.

    Exact normalized name plus exact canonical isomeric SMILES is the
    only automatic attachment path. Broader RDKit-standardized matches
    are reported for review and never transfer experimental values.
    """
    result = {
        "status": "not_matched",
        "matched_compound": None,
        "added_count": 0,
        "message": None,
    }

    if not _is_active_ingredient(record):
        result["status"] = "not_applicable"
        result["message"] = (
            "LogD dataset matching is restricted to active ingredients."
        )
        return result

    names = _record_names(record)
    if not names:
        result["message"] = "No ingredient names are available."
        return result

    chemistry = getattr(record, "chemistry", None)
    if not isinstance(chemistry, dict):
        result["message"] = "No chemical structure section is available."
        return result

    record_smiles = chemistry.get("smiles")
    canonical_record_smiles = _canonicalize_smiles(record_smiles)
    if canonical_record_smiles is None:
        result["status"] = "structure_unavailable"
        result["message"] = (
            "A valid record SMILES is required for LogD matching."
        )
        return result

    dataset = load_experimental_logd_dataset(path)
    candidate_names = {
        observation["compound_name"]
        for observation in dataset
        if _normalize_name(observation["compound_name"]) in names
    }

    if not candidate_names:
        result["message"] = (
            "No exact normalized compound-name or synonym match."
        )
        return result

    if len(candidate_names) > 1:
        result["status"] = "ambiguous_name"
        result["message"] = (
            "Multiple dataset compounds match the supplied names."
        )
        return result

    matched_name = next(iter(candidate_names))
    candidates = [
        observation for observation in dataset
        if observation["compound_name"] == matched_name
    ]

    dataset_structures = {
        observation["canonical_smiles"] for observation in candidates
    }
    if len(dataset_structures) != 1:
        result["status"] = "ambiguous_structure"
        result["message"] = (
            "The matched dataset compound has multiple structures."
        )
        return result

    dataset_smiles = next(iter(dataset_structures))
    if dataset_smiles != canonical_record_smiles:
        dataset_review_key = _standardize_smiles_for_review(
            candidates[0].get("smiles")
        )
        record_review_key = _standardize_smiles_for_review(record_smiles)

        if (
            dataset_review_key is not None
            and dataset_review_key == record_review_key
        ):
            result["status"] = "structure_match_review"
            result["matched_compound"] = matched_name
            result["message"] = (
                "Structures match only after broader RDKit "
                "standardization. Manual chemical-form review is "
                "required; no experimental LogD observations attached."
            )
            return result

        result["status"] = "structure_mismatch"
        result["message"] = (
            "The matched name has a different canonical SMILES."
        )
        return result

    properties = getattr(record, "physicochemical_properties", None)
    if not isinstance(properties, dict):
        result["status"] = "invalid_record"
        result["message"] = (
            "DrugRecord physicochemical properties are unavailable."
        )
        return result

    stored = properties.setdefault("logd", [])
    if not isinstance(stored, list):
        result["status"] = "invalid_record"
        result["message"] = "DrugRecord LogD field must be a list."
        return result

    existing_keys = {
        _observation_key(item)
        for item in stored if isinstance(item, dict)
    }
    added_count = 0

    for observation in candidates:
        item = deepcopy(observation)
        item["identity_match"] = {
            "match_type": "normalized_name_and_canonical_smiles",
            "record_canonical_smiles": canonical_record_smiles,
        }
        key = _observation_key(item)
        if key in existing_keys:
            continue
        stored.append(item)
        existing_keys.add(key)
        added_count += 1

    if added_count and properties.get("data_status") == "not_assessed":
        properties["data_status"] = "partially_assessed"

    result.update({
        "status": "success",
        "matched_compound": matched_name,
        "added_count": added_count,
        "message": (
            "Experimental LogD observations matched and attached."
            if added_count
            else "Matching observations were already present."
        ),
    })
    return result