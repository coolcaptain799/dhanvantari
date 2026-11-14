import json
import uuid

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from database.connection import connect_database


BASE_DIR = Path(__file__).resolve().parent.parent
# Cloud platforms should provide an explicit writable volume path. SQLite is
# suitable for a single-instance pilot; multi-instance production should move
# to a server database before horizontal scaling.
_DATABASE_URL = (
    __import__("os").environ.get("DHANVANTARI_DATABASE_URL")
    or __import__("os").environ.get("DATABASE_URL")
)
DEFAULT_DB_PATH = (
    _DATABASE_URL
    if _DATABASE_URL and _DATABASE_URL.startswith(("postgres://", "postgresql://"))
    else Path(__import__("os").environ.get(
        "DHANVANTARI_DATABASE_PATH", str(BASE_DIR / "data" / "dhanvantari.db")
    )).expanduser()
)


_VALID_PROFILE_TYPES = ("active_ingredient", "product")


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _normalize_name(name):
    return " ".join(name.casefold().split())


def _database_path(db_path=None):
    selected = db_path if db_path is not None else DEFAULT_DB_PATH
    if isinstance(selected, str) and selected.startswith(("postgres://", "postgresql://")):
        return selected
    return Path(selected)


def _row_to_profile(row):
    if row is None:
        return None

    result = dict(row)
    stored_profile = result.pop("profile_json")
    result["profile"] = (
        stored_profile if isinstance(stored_profile, dict)
        else json.loads(stored_profile)
    )
    return result


def save_profile(
    profile,
    *,
    profile_type,
    resolution_scope,
    canonical_name,
    ingredient_rxnorm_id=None,
    product_rxnorm_id=None,
    pubchem_cid=None,
    profile_id=None,
    last_verified_at=None,
    db_path=None,
):
    """Save a complete medicine profile in the configured database backend."""

    if not isinstance(profile, dict):
        raise TypeError("profile must be a dictionary")

    if profile_type not in _VALID_PROFILE_TYPES:
        raise ValueError("Unsupported profile_type")

    if not isinstance(canonical_name, str) or not canonical_name.strip():
        raise ValueError("canonical_name must not be empty")

    if not isinstance(resolution_scope, str) or not resolution_scope.strip():
        raise ValueError("resolution_scope must not be empty")

    schema_version = profile.get("schema_version")
    if not schema_version:
        raise ValueError("Profile is missing schema_version")

    profile_json = json.dumps(
        profile,
        ensure_ascii=False,
        allow_nan=False,
    )

    profile_id = profile_id or str(uuid.uuid4())
    now = _utc_now()
    normalized_name = _normalize_name(canonical_name)
    database_path = _database_path(db_path)

    with closing(connect_database(database_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO medicine_profiles (
                    profile_id,
                    profile_type,
                    resolution_scope,
                    canonical_name,
                    normalized_name,
                    ingredient_rxnorm_id,
                    product_rxnorm_id,
                    pubchem_cid,
                    schema_version,
                    profile_json,
                    created_at,
                    updated_at,
                    last_verified_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    profile_type = excluded.profile_type,
                    resolution_scope = excluded.resolution_scope,
                    canonical_name = excluded.canonical_name,
                    normalized_name = excluded.normalized_name,
                    ingredient_rxnorm_id = excluded.ingredient_rxnorm_id,
                    product_rxnorm_id = excluded.product_rxnorm_id,
                    pubchem_cid = excluded.pubchem_cid,
                    schema_version = excluded.schema_version,
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at,
                    last_verified_at = excluded.last_verified_at
                """,
                (
                    profile_id,
                    profile_type,
                    resolution_scope,
                    canonical_name.strip(),
                    normalized_name,
                    str(ingredient_rxnorm_id) if ingredient_rxnorm_id is not None else None,
                    str(product_rxnorm_id) if product_rxnorm_id is not None else None,
                    str(pubchem_cid) if pubchem_cid is not None else None,
                    str(schema_version),
                    profile_json,
                    now,
                    now,
                    last_verified_at,
                ),
            )

    return profile_id


def get_profile(profile_id, db_path=None):
    """Retrieve a saved medicine profile by its database ID."""

    database_path = _database_path(db_path)

    with closing(connect_database(database_path)) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM medicine_profiles
            WHERE profile_id = ?
            """,
            (profile_id,),
        ).fetchone()

    return _row_to_profile(row)


def get_profiles_by_identity(
    *,
    profile_type,
    ingredient_rxnorm_id=None,
    product_rxnorm_id=None,
    pubchem_cid=None,
    canonical_name=None,
    resolution_scope=None,
    db_path=None,
):
    """Return all profiles matching the supplied, type-scoped identity.

    Identity identifiers are deliberately not interchangeable:
    - active_ingredient profiles accept ingredient_rxnorm_id and pubchem_cid.
    - product profiles accept product_rxnorm_id.

    When multiple identity fields are supplied, all supplied fields must match
    the same database row. Name matching is used only when no stable identifier
    is supplied.
    """

    if profile_type not in _VALID_PROFILE_TYPES:
        raise ValueError("Unsupported profile_type")

    if profile_type == "active_ingredient":
        if product_rxnorm_id is not None:
            raise ValueError(
                "product_rxnorm_id cannot be used to look up an active ingredient profile"
            )
        stable_ids = {
            "ingredient_rxnorm_id": ingredient_rxnorm_id,
            "pubchem_cid": pubchem_cid,
        }
    else:
        if ingredient_rxnorm_id is not None or pubchem_cid is not None:
            raise ValueError(
                "Ingredient identifiers cannot be used to look up a product profile"
            )
        stable_ids = {"product_rxnorm_id": product_rxnorm_id}

    supplied_ids = {
        column: str(value)
        for column, value in stable_ids.items()
        if value is not None
    }

    if not supplied_ids:
        if not isinstance(canonical_name, str) or not canonical_name.strip():
            raise ValueError(
                "Provide a valid type-specific identifier or canonical_name"
            )

    conditions = ["profile_type = ?"]
    parameters = [profile_type]

    for column, value in supplied_ids.items():
        conditions.append(f"{column} = ?")
        parameters.append(value)

    if not supplied_ids:
        conditions.append("normalized_name = ?")
        parameters.append(_normalize_name(canonical_name))

    if resolution_scope is not None:
        if not isinstance(resolution_scope, str) or not resolution_scope.strip():
            raise ValueError("resolution_scope must be a non-empty string")
        conditions.append("resolution_scope = ?")
        parameters.append(resolution_scope.strip())

    query = f"""
        SELECT *
        FROM medicine_profiles
        WHERE {' AND '.join(conditions)}
        ORDER BY updated_at DESC, profile_id ASC
    """

    database_path = _database_path(db_path)
    with closing(connect_database(database_path)) as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [_row_to_profile(row) for row in rows]


def get_profile_by_identity(
    *,
    profile_type,
    ingredient_rxnorm_id=None,
    product_rxnorm_id=None,
    pubchem_cid=None,
    canonical_name=None,
    resolution_scope=None,
    db_path=None,
):
    """Return one identity match, or None if absent or ambiguous.

    Use get_profiles_by_identity() when callers need to inspect multiple matches.
    This function never chooses an arbitrary record when identity is ambiguous.
    """

    matches = get_profiles_by_identity(
        profile_type=profile_type,
        ingredient_rxnorm_id=ingredient_rxnorm_id,
        product_rxnorm_id=product_rxnorm_id,
        pubchem_cid=pubchem_cid,
        canonical_name=canonical_name,
        resolution_scope=resolution_scope,
        db_path=db_path,
    )

    if len(matches) != 1:
        return None

    return matches[0]
