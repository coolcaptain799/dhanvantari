"""Real PostgreSQL integration checks; enabled by TEST_DATABASE_URL in CI."""
import os
import uuid

import pytest

from database.connection import connect_database
from database.migrate import migrate
from database.profile_repository import get_profile, get_profile_by_identity, save_profile


@pytest.fixture(scope="module")
def postgres_url():
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return value


def test_postgresql_migration_and_profile_round_trip(monkeypatch, postgres_url):
    monkeypatch.setenv("DHANVANTARI_DATABASE_URL", postgres_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    result = migrate()
    assert result == {
        "status": "success",
        "backend": "postgresql",
        "schema_version": "001",
    }

    # Applying the same migration again must be safe and must not duplicate
    # the version ledger entry or disrupt existing schema objects.
    second_result = migrate()
    assert second_result == result

    profile_id = str(uuid.uuid4())
    profile = {
        "schema_version": "2.0",
        "profile_type": "active_ingredient",
        "identity": {"generic_name": "Dhanvantari CI fixture"},
        "evidence": {"sources": ["automated PostgreSQL integration test"]},
    }
    saved_id = save_profile(
        profile,
        profile_type="active_ingredient",
        resolution_scope="ingredient",
        canonical_name="Dhanvantari CI fixture",
        ingredient_rxnorm_id="CI-RX-" + profile_id,
        profile_id=profile_id,
        db_path=postgres_url,
    )
    assert saved_id == profile_id

    retrieved = get_profile(profile_id, db_path=postgres_url)
    assert retrieved["profile"] == profile
    assert isinstance(retrieved["profile"], dict)

    matched = get_profile_by_identity(
        profile_type="active_ingredient",
        ingredient_rxnorm_id="CI-RX-" + profile_id,
        db_path=postgres_url,
    )
    assert matched is not None
    assert matched["profile_id"] == profile_id

    with connect_database(postgres_url) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall()
        table_count = connection.execute(
            "SELECT COUNT(*) AS count FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = 'medicine_profiles'"
        ).fetchone()["count"]
    assert [row["version"] for row in versions].count("001") == 1
    assert table_count == 1
