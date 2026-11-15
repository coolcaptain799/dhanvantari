"""Database readiness diagnostics for SQLite and PostgreSQL."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from database.connection import connect_database, database_backend
from database.migrate import SCHEMA_VERSION


_POSTGRES_REQUIRED_INDEXES = {
    "idx_medicine_canonical_name",
    "idx_medicine_normalized_name",
    "idx_medicine_ingredient_rxnorm",
    "idx_medicine_product_rxnorm",
    "idx_medicine_pubchem_cid",
    "idx_medicine_type_normalized_updated",
    "idx_medicine_type_ingredient_pubchem",
    "idx_medicine_type_product_rxnorm",
}


def _postgres_schema_state(connection):
    """Return readiness only when the current migration and required indexes exist."""
    connection.execute("SELECT 1").fetchone()
    objects = connection.execute(
        "SELECT to_regclass('public.medicine_profiles') AS profiles_table, "
        "to_regclass('public.schema_migrations') AS migrations_table"
    ).fetchone()
    if not objects or not objects.get("profiles_table") or not objects.get("migrations_table"):
        return False, None, ["medicine_profiles", "schema_migrations"]

    migration = connection.execute(
        "SELECT version FROM public.schema_migrations ORDER BY version DESC LIMIT 1"
    ).fetchone()
    migration_version = migration.get("version") if migration else None

    index_rows = connection.execute(
        "SELECT indexname FROM pg_indexes "
        "WHERE schemaname = 'public' AND tablename = 'medicine_profiles'"
    ).fetchall()
    present_indexes = {row["indexname"] for row in index_rows}
    missing_indexes = sorted(_POSTGRES_REQUIRED_INDEXES - present_indexes)
    schema_ready = migration_version == SCHEMA_VERSION and not missing_indexes
    return schema_ready, migration_version, missing_indexes


def database_health(db_path=None):
    backend = database_backend(db_path)
    if backend == "sqlite":
        path = Path(db_path) if db_path else Path(
            __import__("os").environ.get(
                "DHANVANTARI_DATABASE_PATH",
                Path(__file__).resolve().parent.parent / "data" / "dhanvantari.db",
            )
        )
        if not path.exists():
            return {
                "status": "unavailable", "backend": backend,
                "database_exists": False, "integrity": "not_checked",
                "foreign_key_violations": None, "schema_ready": False,
            }

    try:
        with closing(connect_database(db_path)) as connection:
            if backend == "postgresql":
                schema_ready, migration_version, missing_indexes = _postgres_schema_state(connection)
                return {
                    "status": "ready" if schema_ready else "degraded",
                    "backend": backend,
                    "database_exists": True,
                    "integrity": "connection_ok",
                    "foreign_key_violations": 0,
                    "schema_ready": schema_ready,
                    "schema_version": migration_version,
                    "missing_schema_objects": missing_indexes,
                }

            integrity_rows = connection.execute("PRAGMA quick_check").fetchall()
            integrity_ok = [row[0] for row in integrity_rows] == ["ok"]
            fk_rows = connection.execute("PRAGMA foreign_key_check").fetchall()
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            schema_ready = "medicine_profiles" in tables
            return {
                "status": "ready" if integrity_ok and not fk_rows and schema_ready else "degraded",
                "backend": backend, "database_exists": True,
                "integrity": "ok" if integrity_ok else "failed",
                "foreign_key_violations": len(fk_rows), "schema_ready": schema_ready,
            }
    except Exception:
        return {
            "status": "degraded", "backend": backend,
            "database_exists": True, "integrity": "error",
            "foreign_key_violations": None, "schema_ready": False,
        }
