from database.connection import _PostgresConnectionAdapter, database_backend


class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, query, parameters=(), **kwargs):
        self.calls.append((query, parameters, kwargs))
        return "cursor"

    def commit(self):
        self.calls.append(("COMMIT", (), {}))

    def close(self):
        self.calls.append(("CLOSE", (), {}))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_adapter_translates_placeholders_and_preserves_parameters():
    raw = FakeConnection()
    adapter = _PostgresConnectionAdapter(raw)
    adapter.execute("SELECT * FROM medicine_profiles WHERE profile_id = ?", ("abc",))
    assert raw.calls[0][0] == "SELECT * FROM medicine_profiles WHERE profile_id = %s"
    assert raw.calls[0][1] == ("abc",)


def test_backend_detection_for_postgresql_and_sqlite():
    assert database_backend("postgresql://user:pass@host/db") == "postgresql"
    assert database_backend("/tmp/dhanvantari-test.db") == "sqlite"
