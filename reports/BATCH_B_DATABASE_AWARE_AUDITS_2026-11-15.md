# Batch B — database-aware catalogue and scientific integrity audits

Date: 2026-11-15

## Delivered

- Added a shared read-only database inventory adapter used by both audit CLIs.
- Both catalogue and scientific-integrity audits now read SQLite and PostgreSQL through the application's existing database connection factory.
- PostgreSQL JSONB profile objects and SQLite JSON text are normalized safely for audit.
- Database credentials and connection strings are never copied into reports or exception messages.
- A missing local SQLite database is not created as a side effect of an audit.
- Added SQLite regression coverage and a PostgreSQL integration test that runs when `TEST_DATABASE_URL` is available.

## Verification boundary

The audit tools inspect stored profile structure and metadata only. They do not validate scientific truth, source authenticity, clinical applicability, or patient safety. PostgreSQL integration is exercised in CI using the temporary PostgreSQL service; the user's eventual hosted database still requires a separate deployment smoke test.

## Local commands after the final combined project download

```powershell
python tools\audit_medicine_catalog.py
python tools\validate_scientific_integrity.py
```

When `DATABASE_URL` or `DHANVANTARI_DATABASE_URL` is configured, both tools inspect that database. Otherwise they inspect the default local SQLite database if it exists.
