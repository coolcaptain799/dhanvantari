"""Apply versioned Dhanvantari schema migrations for the configured backend."""
from datetime import datetime, timezone
from pathlib import Path

from database.connection import connect_database, database_backend

BASE = Path(__file__).resolve().parent
SCHEMA_VERSION = "001"


def migrate():
    backend = database_backend()
    connection = connect_database()
    try:
        if backend == "postgresql":
            sql = (BASE / "migrations" / f"{SCHEMA_VERSION}_postgresql.sql").read_text(
                encoding="utf-8"
            )
            # psycopg 3 supports multi-statement execution when prepare=False.
            connection.execute(sql, prepare=False)
            connection.execute(
                "INSERT INTO schema_migrations (version) VALUES (?) "
                "ON CONFLICT (version) DO NOTHING",
                (SCHEMA_VERSION,),
            )
        else:
            connection.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))
            connection.execute(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at) "
                "VALUES (?, ?)",
                (SCHEMA_VERSION, datetime.now(timezone.utc).isoformat()),
            )
        connection.commit()
        return {"status": "success", "backend": backend, "schema_version": SCHEMA_VERSION}
    finally:
        connection.close()


if __name__ == "__main__":
    print(migrate())
