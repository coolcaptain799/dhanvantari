"""PostgreSQL readiness requires the current migration and all required indexes."""
from contextlib import closing
from unittest.mock import patch

from database.health import _POSTGRES_REQUIRED_INDEXES, database_health
from database.migrate import SCHEMA_VERSION


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakePostgresConnection:
    def __init__(self, *, tables=True, migration=SCHEMA_VERSION, indexes=None):
        self.tables = tables
        self.migration = migration
        self.indexes = set(_POSTGRES_REQUIRED_INDEXES if indexes is None else indexes)
        self.closed = False

    def execute(self, query):
        if query == "SELECT 1":
            return FakeResult([{"ok": 1}])
        if "to_regclass" in query:
            return FakeResult([{
                "profiles_table": "medicine_profiles" if self.tables else None,
                "migrations_table": "schema_migrations" if self.tables else None,
            }])
        if "FROM public.schema_migrations" in query:
            return FakeResult([{"version": self.migration}] if self.migration else [])
        if "FROM pg_indexes" in query:
            return FakeResult([{"indexname": name} for name in sorted(self.indexes)])
        raise AssertionError(f"Unexpected SQL in readiness test: {query}")

    def close(self):
        self.closed = True


def _health(connection):
    with patch("database.health.database_backend", return_value="postgresql"), patch(
        "database.health.connect_database", return_value=connection
    ):
        return database_health("postgresql://test")


def test_postgresql_readiness_requires_current_schema_and_all_indexes():
    connection = FakePostgresConnection()
    result = _health(connection)
    assert result["status"] == "ready"
    assert result["schema_ready"] is True
    assert result["schema_version"] == SCHEMA_VERSION
    assert result["missing_schema_objects"] == []
    assert connection.closed is True


def test_postgresql_readiness_degrades_when_migration_ledger_is_missing():
    result = _health(FakePostgresConnection(tables=False))
    assert result["status"] == "degraded"
    assert result["schema_ready"] is False
    assert set(result["missing_schema_objects"]) == {"medicine_profiles", "schema_migrations"}


def test_postgresql_readiness_degrades_when_migration_is_outdated():
    result = _health(FakePostgresConnection(migration="000"))
    assert result["status"] == "degraded"
    assert result["schema_version"] == "000"


def test_postgresql_readiness_degrades_when_required_index_is_missing():
    missing = next(iter(_POSTGRES_REQUIRED_INDEXES))
    indexes = _POSTGRES_REQUIRED_INDEXES - {missing}
    result = _health(FakePostgresConnection(indexes=indexes))
    assert result["status"] == "degraded"
    assert result["schema_ready"] is False
    assert result["missing_schema_objects"] == [missing]


def test_postgresql_readiness_fails_closed_on_database_errors():
    class BrokenConnection:
        def execute(self, query):
            raise RuntimeError("private database diagnostic")

        def close(self):
            pass

    result = _health(BrokenConnection())
    assert result["status"] == "degraded"
    assert result["schema_ready"] is False
    assert result["integrity"] == "error"
