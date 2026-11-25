"""Import version-controlled partial medicine profiles into the configured database.

Only explicitly marked repository-curated profiles are imported. The importer
never upgrades their evidence status or assigns a scientific verification date.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.profile_repository import save_profile
from engine.scientific_integrity import audit_scientific_integrity


# The legacy UTF-16 acetaminophen profile predates explicit curation markers.
# Its identity is checked before it is tagged in-memory for controlled import.
LEGACY_CURATED_PROFILES = {
    "acetaminophen_live_profile.json": {"canonical_name": "acetaminophen", "rxnorm_id": "161"},
}


def _read_json(path: Path) -> dict:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "utf-16"):
        try:
            value = json.loads(raw.decode(encoding))
            if isinstance(value, dict):
                return value
        except (UnicodeError, json.JSONDecodeError):
            continue
    raise ValueError("profile is not a valid JSON object")


def import_curated_profiles(root: Path = ROOT, db_path=None, dry_run: bool = False) -> list[dict]:
    imported = []
    for path in sorted(root.glob("*_live_profile.json")):
        profile = _read_json(path)
        profile_type = profile.get("profile_type")
        identity = profile.get("identity")
        if profile_type != "active_ingredient" or not isinstance(identity, dict):
            raise ValueError(f"{path.name}: only typed active-ingredient profiles are supported")
        canonical_name = identity.get("generic_name") or identity.get("preferred_name")
        rxnorm_id = identity.get("ingredient_rxnorm_id")

        if profile.get("profile_origin") != "repository_curated":
            legacy = LEGACY_CURATED_PROFILES.get(path.name)
            if not legacy:
                continue
            if (
                not isinstance(canonical_name, str)
                or canonical_name.casefold() != legacy["canonical_name"]
                or str(rxnorm_id) != legacy["rxnorm_id"]
            ):
                raise ValueError(f"{path.name}: legacy curated identity does not match its allowlisted mapping")
            # Mark only the in-memory import copy; the original UTF-16 source
            # file is not rewritten. The profile remains explicitly partial.
            profile = dict(profile)
            profile["profile_origin"] = "repository_curated"
            profile["profile_status"] = "partial_source_review"
            profile["source_review_date"] = "2026-11-15"

        if profile.get("profile_status") != "partial_source_review":
            raise ValueError(f"{path.name}: curated profile must remain explicitly partial")
        if not isinstance(canonical_name, str) or not canonical_name.strip() or not rxnorm_id:
            raise ValueError(f"{path.name}: canonical name and ingredient RxNorm ID are required")

        audit = audit_scientific_integrity(profile, path.name)
        if not audit["structurally_valid"]:
            raise ValueError(f"{path.name}: structural audit failed: {audit['fatal_issues']}")

        identifiers = identity.get("other_identifiers")
        identifiers = identifiers if isinstance(identifiers, dict) else {}
        pubchem_cid = identifiers.get("pubchem_cid")
        profile_id = str(uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"https://dhanvantari.invalid/curated/{profile_type}/{rxnorm_id}",
        ))

        if not dry_run:
            save_profile(
                profile,
                profile_type=profile_type,
                resolution_scope="ingredient",
                canonical_name=canonical_name,
                ingredient_rxnorm_id=rxnorm_id,
                pubchem_cid=pubchem_cid,
                profile_id=profile_id,
                # This is curated source material, not a live-verified cache result.
                last_verified_at=None,
                db_path=db_path,
            )
        imported.append({
            "source": path.name,
            "canonical_name": canonical_name,
            "ingredient_rxnorm_id": str(rxnorm_id),
            "profile_id": profile_id,
            "profile_status": profile["profile_status"],
            "evidence_record_count": audit["evidence_record_count"],
            "traceable_evidence_count": audit["traceable_evidence_count"],
            "dry_run": dry_run,
        })
    return imported


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--db", default=None, help="Optional SQLite path or PostgreSQL URL")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    imported = import_curated_profiles(args.root.resolve(), args.db, args.dry_run)
    print(f"Curated partial profiles discovered: {len(imported)}")
    for item in imported:
        print(
            f"{item['canonical_name']} | RxNorm {item['ingredient_rxnorm_id']} | "
            f"{item['profile_status']} | evidence {item['evidence_record_count']} "
            f"({item['traceable_evidence_count']} traceable) | dry_run={item['dry_run']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
