"""Database connection factory for SQLite development and PostgreSQL deployment."""
from __future__ import annotations

import json
import os
import re
import sqlite3
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 10.0


def _is_postgres_dsn(value):
    return isinstance(value, str) and value.startswith(("postgres://", "postgresql://"))


def _translate_qmark_placeholders(query):
    """Translate DB-API qmark placeholders without touching SQL literals/comments."""
    output = []
    index = 0
    state = "normal"
    dollar_tag = None
    while index < len(query):
        char = query[index]
        next_char = query[index + 1] if index + 1 < len(query) else ""

        if state == "single":
            output.append(char)
            if char == "'" and next_char == "'":
                output.append(next_char)
                index += 2
                continue
            if char == "'":
                state = "normal"
            index += 1
            continue
        if state == "double":
            output.append(char)
            if char == '"' and next_char == '"':
                output.append(next_char)
                index += 2
                continue
            if char == '"':
                state = "normal"
            index += 1
            continue
        if state == "line_comment":
            output.append(char)
            if char == "\n":
                state = "normal"
            index += 1
            continue
        if state == "block_comment":
            if char == "*" and next_char == "/":
                output.extend((char, next_char))
                index += 2
                state = "normal"
                continue
            output.append(char)
            index += 1
            continue
        if state == "dollar_quote":
            if query.startswith(dollar_tag, index):
                output.append(dollar_tag)
                index += len(dollar_tag)
                state = "normal"
                dollar_tag = None
                continue
            output.append(char)
            index += 1
            continue

        if char == "'":
            state = "single"
            output.append(char)
            index += 1
        elif char == '"':
            state = "double"
            output.append(char)
            index += 1
        elif char == "-" and next_char == "-":
            state = "line_comment"
            output.extend((char, next_char))
            index += 2
        elif char == "/" and next_char == "*":
            state = "block_comment"
            output.extend((char, next_char))
            index += 2
        elif char == "$":
            match = re.match(r"\\$[A-Za-z_][A-Za-z0-9_]*\\$|\\$\\$", query[index:])
            if match:
                dollar_tag = match.group(0)
                state = "dollar_quote"
                output.append(dollar_tag)
                index += len(dollar_tag)
            else:
                output.append(char)
                index += 1
        elif char == "?":
            output.append("%s")
            index += 1
        else:
            output.append(char)
            index += 1
    return "".join(output)


class _PostgresConnectionAdapter:
    """Small DB-API adapter so repository SQL can keep SQLite-style placeholders."""

    def __init__(self, connection):
        self._connection = connection

    def execute(self, query, parameters=None, **kwargs):
        values = list(parameters or ())
        if "insert into medicine_profiles" in query.casefold() and len(values) >= 10:
            from psycopg.types.json import Jsonb
            if isinstance(values[9], str):
                values[9] = Jsonb(json.loads(values[9]))
        return self._connection.execute(
            _translate_qmark_placeholders(query), tuple(values), **kwargs
        )

    def executemany(self, query, parameter_rows, **kwargs):
        return self._connection.executemany(
            _translate_qmark_placeholders(query), parameter_rows, **kwargs
        )

    def commit(self):
        return self._connection.commit()

    def rollback(self):
        return self._connection.rollback()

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
