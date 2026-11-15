"""Real PostgreSQL integration checks; enabled by TEST_DATABASE_URL in CI."""
import os
import uuid

import pytest

from database.connection import connect_database
from database.migrate import migrate
from database.profile_repository import (
    get_profile, get_profile_by_identity, get_profiles_by_identity, save_profile,
)


@pytest.fixture(scope="module")
def postgres_url():
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return value


@pytest.fixture
def postgres_environment(monkeypatch, postgres_url):
    monkeypatch.setenv("DHANVANTARI_DATABASE_URL", postgres_url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    result = migrate()
    assert result == {"status": "success", "backend": "postgresql", "schema_version": "001"}
    return postgres_url


def _delete_profiles(db_url, profile_ids):
    if not profile_ids:
        return
    with connect_database(db_url) as connection:
        with connection:
            for profile_id in profile_ids:
                connection.execute("DELETE FROM medicine_profiles WHERE profile_id = ?", (profile_id,))


def _profile(label):
    return {
        "schema_version": "2.0",
        "profile_type": "active_ingredient",
        "identity": {"generic_name": label},
        "evidence": {"sources": ["automated PostgreSQL integration test"]},
    }


def test_postgresql_migration_and_profile_round_trip(postgres_environment):
    db_url = postgres_environment
    result = migrate()
    assert result == {"status": "success", "backend": "postgresql", "schema_version": "001"}
    assert migrate() == result

    profile_id = str(uuid.uuid4())
    try:
        profile = _profile("Dhanvantari CI fixture")
        saved_id = save_profile(
            profile, profile_type="active_ingredient", resolution_scope="ingredient",
            canonical_name="Dhanvantari CI fixture", ingredient_rxnorm_id="CI-RX-" + profile_id,
            profile_id=profile_id, db_path=db_url,
        )
        assert saved_id == profile_id
        retrieved = get_profile(profile_id, db_path=db_url)
        assert retrieved["profile"] == profile
        assert isinstance(retrieved["profile"], dict)

        matched = get_profile_by_identity(
            profile_type="active_ingredient", ingredient_rxnorm_id="CI-RX-" + profile_id,
            db_path=db_url,
        )
        assert matched is not None and matched["profile_id"] == profile_id

        with connect_database(db_url) as connection:
            versions = connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
            table_count = connection.execute(
                "SELECT COUNT(*) AS count FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = 'medicine_profiles'"
            ).fetchone()["count"]
        assert [row["version"] for row in versions].count("001") == 1
        assert table_count == 1
    finally:
        _delete_profiles(db_url, [profile_id])


def test_postgresql_upsert_updates_existing_profile_without_duplicate(postgres_environment):
    db_url, profile_id = postgres_environment, str(uuid.uuid4())
    try:
        first = _profile("PostgreSQL upsert fixture")
        save_profile(first, profile_type="active_ingredient", resolution_scope="ingredient",
                     canonical_name="PostgreSQL upsert fixture", profile_id=profile_id, db_path=db_url)
        original = get_profile(profile_id, db_path=db_url)
        updated = _profile("PostgreSQL upsert fixture updated")
        save_profile(updated, profile_type="active_ingredient", resolution_scope="ingredient",
                     canonical_name="PostgreSQL upsert fixture updated", profile_id=profile_id, db_path=db_url)
        retrieved = get_profile(profile_id, db_path=db_url)
        with connect_database(db_url) as connection:
            count = connection.execute(
                "SELECT COUNT(*) AS count FROM medicine_profiles WHERE profile_id = ?", (profile_id,)
            ).fetchone()["count"]
        assert count == 1
        assert retrieved["profile"] == updated
        assert retrieved["canonical_name"] == "PostgreSQL upsert fixture updated"
        assert retrieved["created_at"] == original["created_at"]
    finally:
        _delete_profiles(db_url, [profile_id])


def test_postgresql_invalid_update_preserves_existing_record(postgres_environment):
    db_url, profile_id = postgres_environment, str(uuid.uuid4())
    try:
        original_profile = _profile("PostgreSQL invalid update fixture")
        save_profile(original_profile, profile_type="active_ingredient", resolution_scope="ingredient",
                     canonical_name="PostgreSQL invalid update fixture", profile_id=profile_id, db_path=db_url)
        with pytest.raises(ValueError, match="schema_version"):
            save_profile({"profile_type": "active_ingredient"}, profile_type="active_ingredient",
                         resolution_scope="ingredient", canonical_name="Should not overwrite",
                         profile_id=profile_id, db_path=db_url)
        preserved = get_profile(profile_id, db_path=db_url)
        assert preserved["profile"] == original_profile
        assert preserved["canonical_name"] == "PostgreSQL invalid update fixture"
    finally:
        _delete_profiles(db_url, [profile_id])


def test_postgresql_ambiguous_name_never_selects_arbitrary_profile(postgres_environment):
    db_url = postgres_environment
    profile_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    canonical_name = "PostgreSQL ambiguous fixture " + str(uuid.uuid4())
    try:
        for profile_id in profile_ids:
            save_profile(_profile(canonical_name), profile_type="active_ingredient",
                         resolution_scope="ingredient", canonical_name=canonical_name,
                         profile_id=profile_id, db_path=db_url)
        matches = get_profiles_by_identity(profile_type="active_ingredient", canonical_name=canonical_name,
                                           resolution_scope="ingredient", db_path=db_url)
        single = get_profile_by_identity(profile_type="active_ingredient", canonical_name=canonical_name,
                                         resolution_scope="ingredient", db_path=db_url)
        assert {item["profile_id"] for item in matches} == set(profile_ids)
        assert single is None
    finally:
        _delete_profiles(db_url, profile_ids)


def test_postgresql_identity_identifier_types_are_not_interchangeable(postgres_environment):
    db_url = postgres_environment
    with pytest.raises(ValueError, match="product_rxnorm_id"):
        get_profiles_by_identity(profile_type="active_ingredient",
                                 product_rxnorm_id="PRODUCT-ID-MUST-NOT-MATCH-INGREDIENT", db_path=db_url)
    with pytest.raises(ValueError, match="Ingredient identifiers"):
        get_profiles_by_identity(profile_type="product",
                                 ingredient_rxnorm_id="INGREDIENT-ID-MUST-NOT-MATCH-PRODUCT", db_path=db_url)
