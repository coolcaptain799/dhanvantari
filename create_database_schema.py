
import sqlite3
from contextlib import closing

from database.connection import connect_database
from pathlib import Path

# Locate the project directory
BASE_DIR = Path(__file__).resolve().parent

# Locate database and schema files
DB_PATH = BASE_DIR / "data" / "dhanvantari.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"

# Check that the schema file exists
if not SCHEMA_PATH.exists():
    raise FileNotFoundError(f"Schema file not found: {SCHEMA_PATH}")

# Connect to the existing database
connection = connect_database(DB_PATH)

try:
    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    # Create the database table and indexes
    connection.executescript(schema)

    # Verify database integrity
    integrity = connection.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    # List created tables
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()

    # List medicine_profiles columns
    columns = connection.execute(
        "PRAGMA table_info(medicine_profiles)"
    ).fetchall()

    # List indexes
    indexes = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='index' "
        "AND tbl_name='medicine_profiles'"
    ).fetchall()

    print("SCHEMA CREATION: SUCCESS")
    print("Database integrity:", integrity)
    print("Tables:", tables)
    print("Column count:", len(columns))
    print("Columns:", [column[1] for column in columns])
    print("Indexes:", [index[0] for index in indexes])

finally:
    connection.close()
