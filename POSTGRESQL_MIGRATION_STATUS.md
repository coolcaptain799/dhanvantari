# PostgreSQL migration status — verified CI baseline

## Implemented

- PostgreSQL DDL for `medicine_profiles` with JSONB profile storage.
- Type-scoped identity indexes matching repository lookup patterns.
- PostgreSQL connection adapter using psycopg 3 and dictionary row results.
- Qmark-to-psycopg placeholder translation that skips quoted strings, quoted identifiers, SQL comments, and dollar-quoted bodies.
- Version ledger table (`schema_migrations`) and schema version `001`.
- SQLite and PostgreSQL migration paths.
- Repository operations for saving, retrieving, and resolving profiles by type-scoped identifiers.
- GitHub Actions PostgreSQL 16 service integration test.

## Verified in GitHub Actions

The successful run for commit `1dadbd6` reported:

- 797 tests passed.
- 66 subtests passed.
- SQLite migration and profile round-trip passed.
- PostgreSQL 16 migration, JSONB profile round-trip, and identity lookup passed.

The adapter hardening in subsequent commits is being verified in the next CI run; do not treat those changes as tested until that run completes.

## Still required before production deployment

- A real hosted PostgreSQL provider connection and secret configuration.
- Production connection pooling / lifecycle policy and provider-specific SSL verification.
- A reviewed SQLite-to-PostgreSQL data export/import procedure with row counts, JSON validation, and identity reconciliation.
- Backup/restore drills, monitoring, rate limiting, authorization, and deployment smoke tests.
- Migration rollback/forward-compatibility policy and operational runbook.
- Load testing with realistic profile sizes and concurrent requests.

## Operational rule

Do not point a public production deployment at PostgreSQL until the hosted-provider connection, migration, read/write round-trip, health checks, backups, and restore path have all been verified. A passing GitHub service-container test proves the adapter against PostgreSQL 16 in CI; it does not prove a hosted deployment is ready.
