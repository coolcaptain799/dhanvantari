# PostgreSQL migration readiness — Step 5.50 groundwork

## Prepared

- PostgreSQL DDL for `medicine_profiles` with JSONB profile storage.
- Type-scoped identity indexes matching the current SQLite repository access patterns.
- Optional psycopg 3 dependency declaration in `requirements-postgresql.txt`.

## Not yet production-enabled

The current `database/profile_repository.py` still uses SQLite-specific connection handling,
`sqlite3.Row`, qmark placeholders, and SQLite transaction semantics. The current runtime
must **not** be pointed at a PostgreSQL `DATABASE_URL`. A PostgreSQL repository adapter,
connection lifecycle, migration runner, and live PostgreSQL integration tests are still
required before external persistent database deployment can be called complete.

## Migration

Apply `database/migrations/postgresql/001_medicine_profiles.sql` to a new PostgreSQL
 database after reviewing it for the target provider. Existing SQLite data migration
requires a separate export/import procedure with row counts, JSON validation, and
identity-index reconciliation; do not copy the SQLite file into a cloud database.
