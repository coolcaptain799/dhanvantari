# PostgreSQL persistence setup

Dhanvantari retains SQLite as its zero-configuration local/test backend. Set
`DATABASE_URL` (or `DHANVANTARI_DATABASE_URL`) to a PostgreSQL connection URL
in the deployment environment to select PostgreSQL.

## Setup

1. Provision a managed PostgreSQL database with TLS enabled.
2. Add `DATABASE_URL` as a secret in the application host. Never commit it.
3. Install dependencies with `pip install -r requirements.txt`.
4. Run `python -m database.migrate` as a release/pre-deploy command.
5. Start the application using the configured production server command.
6. Verify `/api/health/ready` and create/read/update a test profile.

## Verified automated coverage

GitHub Actions currently starts a temporary PostgreSQL 16 service and runs
`database/test_postgres_integration.py`. The integration test applies schema
version `001`, writes a structured profile to JSONB, reads it back, and checks
type-scoped identity lookup. SQLite migration and profile round-trip are also
tested in CI.

## Operational limitations

- PostgreSQL stores `profile_json` as JSONB; SQLite stores JSON text.
- The repository keeps its type-scoped identity rules and ambiguity behavior.
- SQLite is not suitable for ephemeral container filesystems or multi-instance
  production. Use managed PostgreSQL for persistent cloud deployment.
- CI integration does not verify a third-party hosted database, provider TLS
  configuration, backups, restore, pooling, load, or operational monitoring.
- A hosted database URL and credentials must be configured as deployment
  secrets; do not place credentials in source files or chat.
