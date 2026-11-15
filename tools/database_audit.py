"""Shared, read-only database profile inventory for audit tools.

Supports the same SQLite/PostgreSQL configuration as the application. Database
URLs and credentials are never copied into audit output or error messages.
"""
from __future__ import annotations

import json
import os
from contextlib import closing
from pathlib import Path

from database.connection import connect_database, database_backend


AUDIT_COLUMNS = (
    "profile_id", "profile_type", "canonical_name", "normalized_name",
    "ingredient_rxnorm_id", "product_rxnorm_id", "pubchem_cid", "profile_json",
)


def load_medicine_profiles(db_path=None, default_path=None):
    """Return (inventory, rows, errors) without creating a missing SQLite DB."""
    configured = db_path or os.environ.get("DHANVANTARI_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if configured is None:
        configured = default_path
    backend = database_backend(configured)
    is_postgres = backend == "postgresql"
    inventory = {
        "backend": backend,
        "configured": bool(configured),
        "exists": False if not is_postgres else None,
        "table_found": False,
        "records": 0,
        "records_loaded": 0,
    }
    if not is_postgres:
        path = Path(configured).expanduser() if configured else None
        inventory["path"] = str(path) if path else None
        inventory["exists"] = bool(path and path.exists())
        if not path or not path.exists():
            return inventory, [], []

    rows = []
    errors = []
    try:
        with closing(connect_database(configured)) as connection:
            if is_postgres:
                found = connection.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'medicine_profiles'"
                ).fetchall()
                columns = {row["column_name"] for row in found}
                inventory["exists"] = True
            else:
                tables = {
                    row[0] for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "medicine_profiles" not in tables:
                    return inventory, [], []
                columns = {
                    row[1] for row in connection.execute(
                        "PRAGMA table_info(medicine_profiles)"
                    ).fetchall()
                }
            if not columns:
                return inventory, [], []
            inventory["table_found"] = True
            required = {"profile_id", "profile_type", "canonical_name", "profile_json"}
            missing = sorted(required - columns)
            if missing:
                errors.append({
                    "kind": "database_schema",
                    "error": "required_columns_missing:" + ",".join(missing),
                })
                return inventory, [], errors
            selected = [name for name in AUDIT_COLUMNS if name in columns]
            query = (
                "SELECT " + ", ".join(selected) +
                " FROM medicine_profiles ORDER BY canonical_name, profile_id"
            )
            rows = [dict(row) for row in connection.execute(query).fetchall()]
            inventory["records"] = len(rows)
    except Exception as exc:
        # Exception strings from database drivers can contain a DSN or host.
        errors.append({
            "kind": "database",
            "error": "database_read_failed",
            "exception_type": type(exc).__name__,
        })
    return inventory, rows, errors


def decode_stored_profile(value):
    """Decode SQLite JSON text or pass through PostgreSQL JSONB objects."""
    if isinstance(value, dict):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if isinstance(value, str):
        return json.loads(value)
    raise ValueError("profile_json_not_object_or_json_text")
