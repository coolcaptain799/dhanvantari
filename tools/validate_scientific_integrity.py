"""Run a read-only scientific-integrity audit over profile JSON and SQLite/PostgreSQL records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.database_audit import load_medicine_profiles, decode_stored_profile

from engine.scientific_integrity import audit_profile_collection

EXCLUDED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}


def _reject_nonstandard_json_constant(value: str):
    raise ValueError(f"non-standard JSON numeric constant: {value}")


def _decode_profile(path: Path):
    raw = path.read_bytes()
    for encoding in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(
                raw.decode(encoding),
                parse_constant=_reject_nonstandard_json_constant,
            )
        except (UnicodeError, json.JSONDecodeError, ValueError):
            continue
    raise ValueError("profile is not valid UTF-16/UTF-8 JSON")


def _load_profiles(root: Path, db_path, explicit_paths: list[Path], database_only: bool = False):
    profiles = []
    errors = []
    paths = [] if database_only else (explicit_paths or [
        path for path in root.rglob("*profile*.json")
        if not any(part in EXCLUDED for part in path.relative_to(root).parts)
    ])
    seen = set()
    for path in sorted(paths, key=lambda item: str(item).casefold()):
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            source = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
            profiles.append((source, _decode_profile(path)))
        except Exception as exc:
            errors.append({"source": str(path), "error": str(exc), "kind": "profile_json"})

    database, rows, database_errors = load_medicine_profiles(
        db_path, root / "data" / "dhanvantari.db"
    )
    for row in sorted(rows, key=lambda item: str(item.get("profile_id", "")).casefold()):
        profile_id = row.get("profile_id")
        try:
            decoded = decode_stored_profile(row.get("profile_json"))
            json.dumps(decoded, allow_nan=False)
            profiles.append((f"database:{profile_id}", decoded))
            database["records_loaded"] += 1
        except Exception as exc:
            errors.append({
                "source": f"database:{profile_id}",
                "error": "profile_record_decode_failed",
                "exception_type": type(exc).__name__,
                "kind": "database_profile",
            })
    errors.extend(database_errors)
    profiles.sort(key=lambda item: item[0].casefold())
    errors.sort(key=lambda item: (str(item.get("source", "")).casefold(), str(item.get("kind", ""))))
    return profiles, database, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--db", default=None, help="Optional SQLite path or PostgreSQL URL; otherwise use DATABASE_URL / DHANVANTARI_DATABASE_URL")
    parser.add_argument("--report-only", action="store_true", help="Write and summarize findings without failing the process for scientific coverage gaps; malformed sources and unreadable records remain visible in the report.")
    parser.add_argument("--database-only", action="store_true",
                        help="Audit only medicine_profiles rows from the configured SQLite/PostgreSQL database; do not scan profile JSON files.")
    parser.add_argument("--profile", action="append", type=Path, default=[],
                        help="Optional profile JSON path; repeat to audit multiple files. By default, scan profile-named JSON files.")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "scientific_integrity_audit.json")
    args = parser.parse_args()

    root = args.root.resolve()
    db_path = args.db
    profiles, database, errors = _load_profiles(root, db_path, args.profile, database_only=args.database_only)
    report = audit_profile_collection(profiles)
    report["report_schema_version"] = "1.0"
    report["database_inventory"] = database
    report["source_errors"] = errors
    report["source_error_count"] = len(errors)
    report["structural_failure_count"] = report["structurally_invalid_count"]
    invalid_evidence_statuses = {"insufficient_core_metadata", "invalid_field_types"}
    report["invalid_evidence_record_count"] = sum(
        sum(
            count for status, count in profile.get("evidence_status_counts", {}).items()
            if status in invalid_evidence_statuses
        )
        for profile in report["profiles"]
    )
    report["evidence_integrity_failure_count"] = report["invalid_evidence_record_count"]
    report["audit_scope"] = (\n        "SQLite/PostgreSQL medicine_profiles records only; no external retrieval"\n        if args.database_only else\n        "local profile JSON and SQLite/PostgreSQL medicine_profiles records; no external retrieval"\n    )
    report["limitations"] = [
        "Metadata traceability does not authenticate sources or prove scientific truth.",
        "A populated field is not proof of clinical applicability or safety.",
        "Numeric context checks are conservative gap indicators, not a PK/PD comparability model.",
        "PubChem ADME datasets are not counted as complete medicine profiles.",
        "No missing scientific values are inferred, imputed or changed.",
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Profiles audited: {report['profile_count']}")
    print(f"Structurally valid: {report['structurally_valid_count']}")
    print(f"Structurally invalid: {report['structurally_invalid_count']}")
    print(f"Database records loaded: {database['records_loaded']}")
    print(f"Source errors: {len(errors)}")
    quality = report["evidence_quality_summary"]
    print(f"Evidence records: {quality['evidence_record_count']}")
    print(f"Traceable metadata: {quality['traceable_metadata_count']}")
    print(f"Missing core metadata: {quality['missing_core_metadata_count']}")
    print(f"Invalid field types: {quality['invalid_field_type_count']}")
    print(f"Incomplete provenance: {quality['incomplete_provenance_count']}")
    print(f"Incomplete scientific context: {quality['incomplete_scientific_context_count']}")
    print(f"Duplicate evidence groups: {quality['duplicate_evidence_group_count']}")
    for profile in report["profiles"]:
        source = profile.get("source", "unknown")
        print(f"PROFILE_EVIDENCE_STATUS: {source} | {json.dumps(profile.get('evidence_status_counts', {}), sort_keys=True)}")
        for item in profile.get("evidence_records", []):
            if item.get("status") == "insufficient_core_metadata":
                print(
                    f"CORE_METADATA_GAP: {source} {item.get('path')} "
                    f"missing={','.join(item.get('missing_core_fields', []))} "
                    f"source={item.get('source')} type={item.get('evidence_type')} value={item.get('value_preview')}"
                )
            elif item.get("status") == "context_incomplete":
                print(
                    f"SCIENTIFIC_CONTEXT_GAP: {source} {item.get('path')} "
                    f"missing={','.join(item.get('numeric_context_gaps', []))} "
                    f"source={item.get('source')} type={item.get('evidence_type')} value={item.get('value_preview')}"
                )
        provenance_by_domain = {}
        for item in profile.get("evidence_records", []):
            if item.get("status") == "traceability_incomplete":
                parts = str(item.get("path", "$")).split(".")
                domain = parts[1].split("[", 1)[0] if len(parts) > 1 else "$"
                provenance_by_domain[domain] = provenance_by_domain.get(domain, 0) + 1
        if provenance_by_domain:
            print(
                f"PROVENANCE_GAPS_BY_DOMAIN: {source} "
                f"{json.dumps(provenance_by_domain, sort_keys=True)}"
            )
    print(f"Report: {args.output}")
    print("NOTE: structural and metadata integrity is not scientific or clinical validation.")
    findings_present = bool(
        report["structurally_invalid_count"]
        or report["invalid_evidence_record_count"]
        or errors
    )
    if args.report_only:
        if findings_present:
            print("AUDIT FINDINGS PRESENT: inspect the JSON report; report-only mode does not certify scientific completeness.")
        return 0
    return 1 if findings_present else 0


if __name__ == "__main__":
    raise SystemExit(main())
