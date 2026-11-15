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
import sqlite3
from collections import Counter
from pathlib import Path

# Supports both the established tools/ location and a root-level invocation.
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name.casefold() == "tools" else HERE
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
    return {
        "source": source, "name": name.strip() if isinstance(name, str) else None,
        "profile_type": profile_type, "rxnorm_id": str(rx) if rx is not None else None,
        "valid": not issues, "issues": issues,
        "admet_status": (profile.get("admet") or {}).get("prediction_status") if isinstance(profile.get("admet"), dict) else None,
        "special_population_unassessed": [k for k, v in (profile.get("special_populations") or {}).items() if v is None] if isinstance(profile.get("special_populations"), dict) else [],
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
                identity_match = bool(normalized_file_name and normalized_title and (
                    normalized_file_name == normalized_title
                    or normalized_file_name in normalized_title
                    or normalized_title in normalized_file_name
                ))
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
                    "classification": "scientific_dataset_not_complete_medicine_profile",
                })
            else:
                datasets.append({"source": str(path.relative_to(root)), "json_valid": True,
                                 "top_level_type": type(value).__name__,
                                 "classification": "scientific_dataset_not_complete_medicine_profile"})
        except Exception as exc:
            source_errors.append({"source": str(path.relative_to(root)), "error": str(exc), "kind": "dataset"})
    return datasets


def audit_catalog(root=ROOT, db_path=DEFAULT_DB):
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

    db_path = Path(db_path)
    database_inventory = {"path": str(db_path), "exists": db_path.exists(), "table_found": False, "records": 0}
    if db_path.exists():
        try:
            # Explicit close is required on Windows before temp DBs can be removed.
            conn = sqlite3.connect(str(db_path))
            try:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "medicine_profiles" in tables:
                    database_inventory["table_found"] = True
                    columns = {row[1] for row in conn.execute("PRAGMA table_info(medicine_profiles)")}
                    audit_columns = [name for name in (
                        "profile_id", "profile_type", "canonical_name", "normalized_name",
                        "ingredient_rxnorm_id", "product_rxnorm_id", "pubchem_cid", "profile_json"
                    ) if name in columns]
                    rows = conn.execute(
                        "SELECT " + ", ".join(audit_columns) + " FROM medicine_profiles ORDER BY canonical_name"
                    ).fetchall()
                    database_inventory["records"] = len(rows)
                    for row in rows:
                        row_data = dict(zip(audit_columns, row))
                        profile_id = row_data["profile_id"]
                        row_type = row_data["profile_type"]
                        canonical_name = row_data["canonical_name"]
                        try:
                            profile = json.loads(row_data["profile_json"])
                            item = _validate_profile(profile, f"database:{profile_id}")
                            identity = profile.get("identity") if isinstance(profile, dict) else {}
                            identity = identity if isinstance(identity, dict) else {}
                            if item.get("profile_type") != row_type:
                                item["issues"].append("database_profile_type_mismatch")
                            if item.get("name") and item["name"].casefold() != canonical_name.casefold():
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
                            source_errors.append({"source": f"database:{profile_id}", "error": str(exc), "kind": "database_profile"})
            finally:
                conn.close()
        except Exception as exc:
            source_errors.append({"source": str(db_path), "error": str(exc), "kind": "database"})

    keys = Counter((r.get("profile_type"), r.get("rxnorm_id")) for r in records if r.get("rxnorm_id"))
    duplicate_ids = [{"profile_type": k[0], "rxnorm_id": k[1], "count": n} for k, n in keys.items() if n > 1]
    datasets = _inventory_datasets(root, source_errors, records)
    return {
        "audit_type": "read_only_profile_and_dataset_inventory",
        "project_root": str(root),
        "scope": "all non-environment profile-named JSON files recursively, SQLite medicine_profiles table, and PubChem ADME dataset JSON files",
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
            "Structural validity does not establish scientific or clinical correctness."
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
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
