"""Database connection factory for SQLite development and PostgreSQL deployment."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_TIMEOUT_SECONDS = 10.0


def _is_postgres_dsn(value):
    return isinstance(value, str) and value.startswith(("postgres://", "postgresql://"))


class _PostgresConnectionAdapter:
    """Small DB-API adapter so repository SQL can keep SQLite-style placeholders."""
    def __init__(self, connection):
        self._connection = connection

    def execute(self, query, parameters=None, **kwargs):
        values = list(parameters or ())
        if "INSERT INTO medicine_profiles" in query and len(values) >= 10:
            try:
                from psycopg.types.json import Jsonb
                if isinstance(values[9], str):
                    import json
                    values[9] = Jsonb(json.loads(values[9]))
            except (ImportError, ValueError, TypeError):
                pass
        return self._connection.execute(
            query.replace("?", "%s"), tuple(values), **kwargs
        )

    def commit(self):
        return self._connection.commit()

    def close(self):
        return self._connection.close()

    def __enter__(self):
        self._connection.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._connection.__exit__(exc_type, exc, tb)


def connect_database(db_path=None, *, timeout=None):
    """Connect using DATABASE_URL when configured, otherwise SQLite.

    PostgreSQL is an optional production dependency (psycopg 3). SQLite
    remains the zero-configuration local/test backend.
    """
    configured_path = db_path or os.environ.get("DHANVANTARI_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if _is_postgres_dsn(configured_path):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL DATABASE_URL is configured but psycopg is not installed"
            ) from exc
        configured_timeout = timeout if timeout is not None else os.environ.get(
            "DHANVANTARI_DATABASE_TIMEOUT", DEFAULT_TIMEOUT_SECONDS
        )
        try:
            timeout_seconds = min(max(float(configured_timeout), 0.1), 60.0)
        except (TypeError, ValueError):
            timeout_seconds = DEFAULT_TIMEOUT_SECONDS
        connection = psycopg.connect(
            configured_path,
            connect_timeout=max(1, int(timeout_seconds)),
            row_factory=dict_row,
        )
        return _PostgresConnectionAdapter(connection)

    path = Path(configured_path or os.environ.get(
        "DHANVANTARI_DATABASE_PATH",
        Path(__file__).resolve().parent.parent / "data" / "dhanvantari.db",
    )).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    configured = timeout if timeout is not None else os.environ.get(
        "DHANVANTARI_SQLITE_TIMEOUT", DEFAULT_TIMEOUT_SECONDS
    )
    try:
        timeout_seconds = min(max(float(configured), 0.1), 60.0)
    except (TypeError, ValueError):
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS

    connection = sqlite3.connect(
        str(path), timeout=timeout_seconds, isolation_level="DEFERRED"
    )
    connection.row_factory = sqlite3.Row
    connection.execute(f"PRAGMA busy_timeout = {int(timeout_seconds * 1000)}")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA synchronous = NORMAL")
    if os.environ.get("DHANVANTARI_SQLITE_WAL", "0").strip().lower() in {
        "1", "true", "yes"
    }:
        connection.execute("PRAGMA journal_mode = WAL")
    return connection


def database_backend(db_path=None):
    configured = db_path or os.environ.get("DHANVANTARI_DATABASE_URL") or os.environ.get("DATABASE_URL")
    return "postgresql" if _is_postgres_dsn(configured) else "sqlite"
