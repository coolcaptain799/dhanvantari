from database.connection import (
    _PostgresConnectionAdapter,
    _translate_qmark_placeholders,
    database_backend,
)


class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, query, parameters=(), **kwargs):
        self.calls.append((query, parameters, kwargs))
        return "cursor"

    def executemany(self, query, parameter_rows, **kwargs):
        self.calls.append((query, parameter_rows, kwargs))
        return "many"

    def commit(self):
        self.calls.append(("COMMIT", (), {}))

    def rollback(self):
        self.calls.append(("ROLLBACK", (), {}))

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


def test_placeholder_translation_ignores_quoted_question_marks_and_comments():
    query = "SELECT '?' AS literal, \"?\" AS ident WHERE id = ? -- ?\n/* ? */ AND code = ?"
    assert _translate_qmark_placeholders(query) == (
        "SELECT '?' AS literal, \"?\" AS ident WHERE id = %s -- ?\n/* ? */ AND code = %s"
    )


def test_placeholder_translation_preserves_dollar_quoted_function_body():
    query = "SELECT $$ ? is literal $$, $body$ ? too $body$ WHERE id = ?"
    assert _translate_qmark_placeholders(query) == (
        "SELECT $$ ? is literal $$, $body$ ? too $body$ WHERE id = %s"
    )


def test_adapter_exposes_executemany_and_rollback():
    raw = FakeConnection()
    adapter = _PostgresConnectionAdapter(raw)
    assert adapter.executemany("INSERT INTO t VALUES (?)", [(1,), (2,)]) == "many"
    adapter.rollback()
    assert raw.calls[0][0] == "INSERT INTO t VALUES (%s)"
    assert raw.calls[1][0] == "ROLLBACK"


def test_backend_detection_for_postgresql_and_sqlite():
    assert database_backend("postgresql://user:pass@host/db") == "postgresql"
    assert database_backend("/tmp/dhanvantari-test.db") == "sqlite"
