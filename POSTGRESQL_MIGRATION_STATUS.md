# PostgreSQL migration status — verified CI baseline

## Implemented

- PostgreSQL DDL for `medicine_profiles` with JSONB profile storage.
- Type-scoped identity indexes matching repository lookup patterns.
- PostgreSQL connection adapter using psycopg 3 and dictionary row results.
- SQL qmark placeholder translation that preserves quoted strings, quoted identifiers, comments and dollar-quoted bodies.
- Version ledger table (`schema_migrations`) and schema version `001`.
- SQLite and PostgreSQL migration paths.
- Repository save, retrieve and type-scoped identity lookup operations.
- PostgreSQL 16 service-container integration test in GitHub Actions.

## Latest verified GitHub Actions run

- Commit: `61c800943bba7a6159e1e08e418319b6ee9aab95`
- Workflow run: [43562409691](https://github.com/coolcaptain799/Dhanvantari/actions/runs/43562409691)
- Result: **success**
- Full pytest suite: **804 passed, 66 subtests passed**
- Python package compilation: passed
- SQLite schema migration and profile JSON round-trip: passed
- PostgreSQL 16 schema migration, JSONB profile round-trip and type-scoped identity lookup: passed

These results supersede earlier historical test counts in this file and earlier audit reports. They demonstrate CI behavior against a temporary PostgreSQL 16 service, not a hosted production database.

## Still required before production deployment

- A real hosted PostgreSQL provider connection and secret configuration.
- Provider-specific TLS/SSL verification and connection lifecycle/pooling policy.
- A reviewed SQLite-to-PostgreSQL export/import procedure with row counts, JSON validation and identity reconciliation.
- Backup/restore drills, monitoring, rate limiting, authorization and deployment smoke tests.
- Migration rollback/forward-compatibility policy and operational runbook.
- Load testing with realistic profile sizes and concurrent requests.
- Live external-source smoke tests from the actual deployment environment.

## Operational rule

Do not point a public production deployment at PostgreSQL until hosted-provider connectivity, migration, read/write round-trip, health checks, backups and restore path have been verified. A passing GitHub service-container test does not prove a hosted deployment is ready.
