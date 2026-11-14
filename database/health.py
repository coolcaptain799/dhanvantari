"""Database readiness diagnostics for SQLite and PostgreSQL."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from database.connection import connect_database, database_backend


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
                connection.execute("SELECT 1").fetchone()
                row = connection.execute(
                    "SELECT to_regclass('public.medicine_profiles') AS table_name"
                ).fetchone()
                schema_ready = bool(row and row.get("table_name"))
                return {
                    "status": "ready" if schema_ready else "degraded",
                    "backend": backend, "database_exists": True,
                    "integrity": "connection_ok", "foreign_key_violations": 0,
                    "schema_ready": schema_ready,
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
