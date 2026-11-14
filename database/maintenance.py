"""Explicit, verified database maintenance helpers; never run implicitly."""
from __future__ import annotations

import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from database.connection import connect_database


def _verify_database(path: Path) -> None:
    with closing(sqlite3.connect(str(path))) as connection:
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise sqlite3.DatabaseError("Database backup failed integrity_check")
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise sqlite3.DatabaseError(
                f"Database backup contains {len(violations)} foreign-key violation(s)"
            )


def backup_database(source_path, destination_path):
    """Create and verify a consistent SQLite backup, replacing destination atomically."""
    source = Path(source_path)
    destination = Path(destination_path)
    if not source.exists():
        raise FileNotFoundError(source)
    if source.resolve() == destination.resolve():
        raise ValueError("Backup destination must differ from source database")
    destination.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent)
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with closing(connect_database(source)) as source_connection:
            with closing(sqlite3.connect(str(temporary))) as destination_connection:
                source_connection.backup(destination_connection)
                destination_connection.commit()
        _verify_database(temporary)
        os.replace(temporary, destination)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    return destination
