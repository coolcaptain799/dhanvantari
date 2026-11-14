
CREATE TABLE IF NOT EXISTS medicine_profiles (
    profile_id TEXT PRIMARY KEY,

    profile_type TEXT NOT NULL
        CHECK (profile_type IN ('active_ingredient', 'product')),

    resolution_scope TEXT NOT NULL,

    canonical_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,

    ingredient_rxnorm_id TEXT,
    product_rxnorm_id TEXT,
    pubchem_cid TEXT,

    schema_version TEXT NOT NULL,

    profile_json TEXT NOT NULL
        CHECK (json_valid(profile_json)),

    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_verified_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_medicine_canonical_name
ON medicine_profiles(canonical_name);

CREATE INDEX IF NOT EXISTS idx_medicine_normalized_name
ON medicine_profiles(normalized_name);

CREATE INDEX IF NOT EXISTS idx_medicine_ingredient_rxnorm
ON medicine_profiles(ingredient_rxnorm_id);

CREATE INDEX IF NOT EXISTS idx_medicine_product_rxnorm
ON medicine_profiles(product_rxnorm_id);

CREATE INDEX IF NOT EXISTS idx_medicine_pubchem_cid
ON medicine_profiles(pubchem_cid);

-- Composite indexes support the repository's type-scoped identity and
-- normalized-name lookup patterns without imposing uniqueness on ambiguous
-- real-world medicine identities.
CREATE INDEX IF NOT EXISTS idx_medicine_type_normalized_updated
ON medicine_profiles(profile_type, normalized_name, updated_at);

CREATE INDEX IF NOT EXISTS idx_medicine_type_ingredient_pubchem
ON medicine_profiles(profile_type, ingredient_rxnorm_id, pubchem_cid);

CREATE INDEX IF NOT EXISTS idx_medicine_type_product_rxnorm
ON medicine_profiles(profile_type, product_rxnorm_id);

-- Version ledger keeps schema upgrades explicit and repeatable.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);
