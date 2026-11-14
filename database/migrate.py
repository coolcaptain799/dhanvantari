"""Apply the Dhanvantari schema for the configured database backend."""
from pathlib import Path
from database.connection import connect_database, database_backend

BASE = Path(__file__).resolve().parent


def migrate():
    backend = database_backend()
    connection = connect_database()
    try:
        if backend == "postgresql":
            sql = (BASE / "migrations" / "001_postgresql.sql").read_text()
            connection.execute(sql, prepare=False)
        else:
            connection.executescript((BASE / "schema.sql").read_text())
        connection.commit()
        return {"status": "success", "backend": backend}
    finally:
        connection.close()


if __name__ == "__main__":
    print(migrate())
