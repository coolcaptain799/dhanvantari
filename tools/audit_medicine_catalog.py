"""Read-only inventory and structural audit for Dhanvantari medicine data.

Scans structured profile JSON files, the SQLite medicine_profiles table, and
known PubChem ADME datasets. Dataset files are reported separately and are
never misrepresented as complete clinical medicine profiles.
"""
from __future__ import annotations
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

# Supports both the established tools/ location and a root-level invocation.
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name.casefold() == "tools" else HERE
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.database_audit import load_medicine_profiles, decode_stored_profile
from engine.scientific_integrity import audit_scientific_integrity, SPECIAL_POPULATION_DOMAINS
DEFAULT_DB = ROOT / "data" / "dhanvantari.db"
VALID_TYPES = {"active_ingredient", "product"}
EXCLUDED_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".git", "node_modules"}


def _decode_json(path: Path):
    raw = path.read_bytes()
    for encoding in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeError, json.JSONDecodeError):
            continue
    raise ValueError("not valid UTF-16/UTF-8 JSON")


def _walk(value, path="$", findings=None):
    findings = findings if findings is not None else []
    if isinstance(value, dict):
        for key, child in value.items():
            _walk(child, f"{path}.{key}", findings)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _walk(child, f"{path}[{index}]", findings)
    elif isinstance(value, float) and not math.isfinite(value):
        findings.append({"path": path, "issue": "non_finite_number"})
    elif isinstance(value, str) and value.startswith("ADMEEvidence("):
        findings.append({"path": path, "issue": "stringified_adme_evidence"})
    return findings


def _validate_profile(profile, source):
    issues = []
    if not isinstance(profile, dict):
        return {"source": source, "valid": False, "issues": ["profile_not_object"]}
    identity = profile.get("identity")
    if not isinstance(identity, dict):
        identity = {}
        issues.append("identity_missing_or_not_object")
    name = identity.get("generic_name") or identity.get("product_name") or identity.get("preferred_name")
    if not isinstance(name, str) or not name.strip():
        issues.append("canonical_identity_name_missing")
    profile_type = profile.get("profile_type")
    if profile_type not in VALID_TYPES:
        issues.append("unsupported_or_missing_profile_type")
    if profile.get("schema_version") != "2.0":
        issues.append("schema_version_not_2.0")
    if not isinstance(profile.get("special_populations"), dict):
        issues.append("special_populations_domain_missing")
    if not isinstance(profile.get("admet"), dict):
        issues.append("admet_domain_missing")
    issues.extend(item["issue"] + ":" + item["path"] for item in _walk(profile))
    rx = identity.get("ingredient_rxnorm_id") if profile_type == "active_ingredient" else identity.get("product_rxnorm_id")
    scientific_audit = audit_scientific_integrity(profile, source)
    populations = profile.get("special_populations")
    populations = populations if isinstance(populations, dict) else {}
    return {
        "source": source, "name": name.strip() if isinstance(name, str) else None,
        "profile_type": profile_type, "rxnorm_id": str(rx) if rx is not None else None,
        "valid": not issues, "issues": issues,
        "admet_status": (profile.get("admet") or {}).get("prediction_status") if isinstance(profile.get("admet"), dict) else None,
        "special_population_unassessed": [
            domain for domain in SPECIAL_POPULATION_DOMAINS
            if domain not in populations or populations.get(domain) is None
        ],
        "scientific_coverage_gaps": scientific_audit["coverage_gaps"],
        "evidence_record_count": scientific_audit["evidence_record_count"],
        "traceable_evidence_count": scientific_audit["traceable_evidence_count"],
        "evidence_status_counts": scientific_audit["evidence_status_counts"],
        "scientific_validity_assessed": False,
    }


def _inside_excluded(path: Path, root: Path) -> bool:
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return True
    return any(part in EXCLUDED_DIRS for part in parts)


def _normalize_identity_name(value):
    """Normalize a source/file identity for conservative exact-name matching."""
    if not isinstance(value, str):
        return ""
    value = value.casefold().replace("_", " ").replace("-", " ")
    return " ".join(re.findall(r"[a-z0-9]+", value))


def _inventory_datasets(root: Path, source_errors: list, profiles=None):
    datasets = []
    profiles = profiles or []
    profile_names = {
        _normalize_identity_name(item.get("name")): item
        for item in profiles if item.get("name")
    }
    for path in sorted(root.rglob("*.json")):
        if _inside_excluded(path, root):
            continue
        if not (path.name.casefold().startswith("pubchem_") and "_adme" in path.stem.casefold()):
            continue
        try:
            value = _decode_json(path)
            if isinstance(value, dict):
                record = value.get("Record") if isinstance(value, dict) else None
                if isinstance(record, list):
                    record = record[0] if len(record) == 1 else None
                if not isinstance(record, dict):
                    record = {}
                filename_name = path.stem.casefold().removeprefix("pubchem_").removesuffix("_adme")
                record_title = record.get("RecordTitle")
                normalized_file_name = _normalize_identity_name(filename_name)
                normalized_title = _normalize_identity_name(record_title)
                matched_profile = profile_names.get(normalized_file_name)
                # Dataset filenames are hints, not identity evidence. Require
                # an exact normalized title match; substring matches can silently
                # associate distinct medicines (for example, "met" and "metformin").
                identity_match = bool(
                    normalized_file_name
                    and normalized_title
                    and normalized_file_name == normalized_title
                )
                # Count PubChem compound records, not top-level JSON keys.
                # A normal PUG-View response is a mapping with one "Record"
                # object; len(value) would count wrapper keys and overstate
                # the number of compounds in the dataset.
                record_count = (
                    len(value.get("Record", []))
                    if isinstance(value.get("Record"), list)
                    else 1 if isinstance(value.get("Record"), dict) else 0
                )
                datasets.append({
                    "source": str(path.relative_to(root)),
                    "json_valid": True,
                    "top_level_keys": sorted(value.keys()),
                    "record_count": record_count,
                    "pubchem_cid": record.get("RecordNumber"),
                    "record_title": record_title,
                    "filename_identity": filename_name,
                    "source_identity_consistent": identity_match,
                    "profile_coverage": "profile_present" if matched_profile else "dataset_only_no_profile",
                    "matched_profile_source": matched_profile.get("source") if matched_profile else None,
                    # A filename/title mismatch is an identity-resolution problem,
                    # not evidence that the dataset belongs to the filename medicine.
                    "support_state": (
                        "ambiguous_identity" if not identity_match
                        else "partial_profile" if matched_profile
                        else "dataset_only"
                    ),
                    "classification": "scientific_dataset_not_complete_medicine_profile",
                })
            else:
                datasets.append({"source": str(path.relative_to(root)), "json_valid": True,
                                 "top_level_type": type(value).__name__,
                                 "classification": "scientific_dataset_not_complete_medicine_profile"})
        except Exception as exc:
            source_errors.append({"source": str(path.relative_to(root)), "error": str(exc), "kind": "dataset"})
    return datasets


def audit_catalog(root=ROOT, db_path=None):
    root = Path(root).resolve()
    records, source_errors = [], []
    for path in sorted(root.rglob("*.json")):
        if _inside_excluded(path, root):
            continue
        if "profile" not in path.name.casefold():
            continue
        try:
            records.append(_validate_profile(_decode_json(path), str(path.relative_to(root))))
        except Exception as exc:
            source_errors.append({"source": str(path.relative_to(root)), "error": str(exc), "kind": "profile_json"})

    database_inventory, database_rows, database_errors = load_medicine_profiles(
        db_path, DEFAULT_DB
    )
    source_errors.extend(database_errors)
    for row_data in database_rows:
        profile_id = row_data.get("profile_id")
        row_type = row_data.get("profile_type")
        canonical_name = row_data.get("canonical_name")
        try:
            profile = decode_stored_profile(row_data.get("profile_json"))
            item = _validate_profile(profile, f"database:{profile_id}")
            identity = profile.get("identity") if isinstance(profile, dict) else {}
            identity = identity if isinstance(identity, dict) else {}
            if item.get("profile_type") != row_type:
                item["issues"].append("database_profile_type_mismatch")
            if item.get("name") and item["name"].casefold() != str(canonical_name or "").casefold():
                item["issues"].append("database_canonical_name_mismatch")
            normalized_name = row_data.get("normalized_name")
            expected_normalized = _normalize_identity_name(canonical_name)
            if normalized_name is not None and _normalize_identity_name(normalized_name) != expected_normalized:
                item["issues"].append("database_normalized_name_mismatch")
            for column, identity_key in (
                ("ingredient_rxnorm_id", "ingredient_rxnorm_id"),
                ("product_rxnorm_id", "product_rxnorm_id"),
            ):
                if column in row_data and str(row_data.get(column) or "") != str(identity.get(identity_key) or ""):
                    item["issues"].append(f"database_{column}_mismatch")
            if "pubchem_cid" in row_data:
                identifiers = identity.get("other_identifiers")
                identifiers = identifiers if isinstance(identifiers, dict) else {}
                embedded_cid = identity.get("pubchem_cid") or identifiers.get("pubchem_cid") or identifiers.get("PubChem CID")
                if embedded_cid is not None and str(row_data.get("pubchem_cid") or "") != str(embedded_cid):
                    item["issues"].append("database_pubchem_cid_mismatch")
            item["valid"] = not item["issues"]
            records.append(item)
        except Exception as exc:
            source_errors.append({
                "source": f"database:{profile_id}",
                "error": "profile_record_decode_failed",
                "exception_type": type(exc).__name__,
                "kind": "database_profile",
            })

    keys = Counter((r.get("profile_type"), r.get("rxnorm_id")) for r in records if r.get("rxnorm_id"))
    duplicate_ids = [{"profile_type": k[0], "rxnorm_id": k[1], "count": n} for k, n in keys.items() if n > 1]
    datasets = _inventory_datasets(root, source_errors, records)

    # Structural validity is deliberately not labelled "complete": completeness
    # requires domain-specific scientific coverage and independent review.
    profile_support = [
        {
            "name": item.get("name"),
            "source": item.get("source"),
            "profile_type": item.get("profile_type"),
            "rxnorm_id": item.get("rxnorm_id"),
            "support_state": "partial_profile" if item.get("valid") else "ambiguous_identity",
            "structurally_valid": bool(item.get("valid")),
        }
        for item in records
    ]
    dataset_support = [
        {
            "name": item.get("filename_identity"),
            "source": item.get("source"),
            "pubchem_cid": item.get("pubchem_cid"),
            "support_state": item.get("support_state", "dataset_only"),
            "matched_profile_source": item.get("matched_profile_source"),
        }
        for item in datasets
    ]
    support_states = profile_support + dataset_support
    support_state_counts = dict(Counter(
        item["support_state"] for item in support_states
    ))

    return {
        "audit_type": "read_only_profile_and_dataset_inventory",
        "support_state_definitions": {
            "partial_profile": "A structurally valid profile record exists; this is not a claim of complete scientific or clinical coverage.",
            "dataset_only": "A source dataset exists but no matching medicine profile was found.",
            "ambiguous_identity": "The record is structurally invalid or its source identity does not match the dataset filename.",
            "complete_profile": "Not assigned by this structural inventory; requires domain coverage and independent scientific review.",
            "no_verified_source_record": "Not inferable from an inventory of existing files; requires an explicit requested-medicine catalogue and source queries."
        },
        "support_states": support_states,
        "support_state_counts": support_state_counts,
        "project_root": str(root),
        "scope": "all non-environment profile-named JSON files recursively, configured SQLite/PostgreSQL medicine_profiles table, and PubChem ADME dataset JSON files",
        "profile_count": len(records),
        "valid_profile_count": sum(r.get("valid", False) for r in records),
        "invalid_profile_count": sum(not r.get("valid", False) for r in records),
        "profiles": records,
        "database_inventory": database_inventory,
        "dataset_count": len(datasets),
        "datasets": datasets,
        "duplicate_type_scoped_rxnorm_ids": duplicate_ids,
        "source_errors": source_errors,
        "limitations": [
            "PubChem ADME dataset files are inventoried separately and are not counted as complete medicine profiles.",
            "PubChem filename identity is compared with the source RecordTitle; profile coverage is matched conservatively by normalized filename identity.",
            "A dataset-only medicine requires profile assembly and validation before it can be represented as a complete clinical medicine profile.",
            "This inventory does not discover every medicine that external providers could resolve dynamically.",
            "Missing or null scientific fields are reported as unknown, never inferred as negative or safe.",
            "Structural validity does not establish scientific or clinical correctness.",
            "This inventory assigns partial_profile to structurally valid records; it never upgrades a record to complete_profile.",
            "No_verified_source_record requires a defined medicine universe and explicit source-resolution attempts, neither of which can be inferred from files present."
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=None, help="Optional SQLite path or PostgreSQL URL; otherwise use DATABASE_URL / DHANVANTARI_DATABASE_URL")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "medicine_catalog_audit.json")
    args = parser.parse_args()
    result = audit_catalog(ROOT, args.db)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Profiles inspected: {result['profile_count']}")
    print(f"Structurally valid: {result['valid_profile_count']}")
    print(f"Structurally invalid: {result['invalid_profile_count']}")
    print(f"Scientific dataset files inventoried separately: {result['dataset_count']}")
    print(f"Duplicate type-scoped RxNorm IDs: {len(result['duplicate_type_scoped_rxnorm_ids'])}")
    print(f"Source errors: {len(result['source_errors'])}")
    print(f"Report: {args.output}")
    print("NOTE: dataset inventory is not equivalent to full clinical profile coverage or clinical validation.")

if __name__ == "__main__":
    main()
