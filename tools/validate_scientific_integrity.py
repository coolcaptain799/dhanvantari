"""Run the read-only scientific-integrity audit over local profile JSON and SQLite records."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.scientific_integrity import audit_profile_collection

EXCLUDED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}


def _decode_profile(path: Path):
    raw = path.read_bytes()
    for encoding in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeError, json.JSONDecodeError):
            continue
    raise ValueError("profile is not valid UTF-16/UTF-8 JSON")


def _load_profiles(root: Path, db_path: Path, explicit_paths: list[Path]):
    profiles = []
    errors = []
    paths = explicit_paths or [
        path for path in root.rglob("*profile*.json")
        if not any(part in EXCLUDED for part in path.relative_to(root).parts)
    ]
    seen = set()
    for path in paths:
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            profiles.append((str(path.relative_to(root)) if path.is_relative_to(root) else str(path), _decode_profile(path)))
        except Exception as exc:
            errors.append({"source": str(path), "error": str(exc), "kind": "profile_json"})

    database = {"path": str(db_path), "exists": db_path.exists(), "records_loaded": 0}
    if db_path.exists():
        connection = sqlite3.connect(str(db_path))
        try:
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "medicine_profiles" in tables:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(medicine_profiles)")}
                if {"profile_id", "profile_json"}.issubset(columns):
                    rows = connection.execute(
                        "SELECT profile_id, profile_json FROM medicine_profiles ORDER BY profile_id"
                    ).fetchall()
                    for profile_id, raw in rows:
                        try:
                            profiles.append((f"database:{profile_id}", json.loads(raw)))
                            database["records_loaded"] += 1
                        except Exception as exc:
                            errors.append({"source": f"database:{profile_id}", "error": str(exc), "kind": "database_profile"})
        finally:
            connection.close()

    return profiles, database, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "dhanvantari.db")
    parser.add_argument("--profile", action="append", type=Path, default=[],
                        help="Optional profile JSON path; repeat to audit multiple files. By default, scan profile-named JSON files.")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "scientific_integrity_audit.json")
    args = parser.parse_args()

    root = args.root.resolve()
    db_path = args.db.resolve()
    profiles, database, errors = _load_profiles(root, db_path, args.profile)
    report = audit_profile_collection(profiles)
    report["database_inventory"] = database
    report["source_errors"] = errors
    report["source_error_count"] = len(errors)
    report["structural_failure_count"] = report["structurally_invalid_count"]
    report["audit_scope"] = "local profile JSON and SQLite medicine_profiles records; no external retrieval"
    report["limitations"] = [
        "Metadata traceability does not authenticate sources or prove scientific truth.",
        "A populated field is not proof of clinical applicability or safety.",
        "Numeric context checks are conservative gap indicators, not a PK/PD comparability model.",
        "PubChem ADME datasets are not counted as complete medicine profiles.",
        "No missing scientific values are inferred, imputed or changed.",
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Profiles audited: {report['profile_count']}")
    print(f"Structurally valid: {report['structurally_valid_count']}")
    print(f"Structurally invalid: {report['structurally_invalid_count']}")
    print(f"Database records loaded: {database['records_loaded']}")
    print(f"Source errors: {len(errors)}")
    print(f"Report: {args.output}")
    print("NOTE: structural and metadata integrity is not scientific or clinical validation.")
    return 1 if report["structurally_invalid_count"] or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
