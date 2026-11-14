# Dhanvantari external deployment readiness (pilot)

## Implemented deployment foundation

- Docker image for the Python HTTP API and static web application.
- Render Blueprint candidate with a generated bearer-token secret.
- Runtime support for the platform-provided `PORT`.
- Configurable SQLite path for local/container testing.
- Startup schema migration and health/readiness endpoints.
- Optional PostgreSQL persistence through psycopg 3 and `DATABASE_URL`/`DHANVANTARI_DATABASE_URL`.

## Verified in CI

The latest successful GitHub Actions run (commit
`61c800943bba7a6159e1e08e418319b6ee9aab95`) passed the complete regression
suite (**804 tests and 66 subtests**), Python compilation, SQLite migration and
profile round-trip, and PostgreSQL 16 migration/JSONB round-trip/identity lookup.

This is automated CI verification only. No public service has been deployed,
and no hosted PostgreSQL provider has been connected or tested.

## Free-tier storage limitation

A free web-service filesystem may be ephemeral and may not provide persistent
disks. The supplied Render Blueprint currently points to a local SQLite path;
treat that configuration as a disposable pilot only. Do not store persistent
production profiles or clinical workflow data there. For a persistent pilot,
configure a managed PostgreSQL service and provide its connection URL through
the host's secret/environment settings.

SQLite is single-instance storage. Do not horizontally scale this service or
run multiple API replicas against the same SQLite file.

## Required before public production

- Hosted PostgreSQL connectivity, provider TLS verification and migrations.
- Authentication/authorization design, rate limiting and abuse controls.
- HTTPS/domain and secure secret rotation.
- Backup/restore drills, monitoring, alerting and operational ownership.
- Load and concurrency testing.
- Live source availability and end-to-end validation from the deployed region.
- Scientific and clinical expert validation of evidence interpretation.

## Deployment boundary

The Docker and Render files are deployment packaging, not evidence of an
existing deployment. Provider account authorization, hosted database
configuration and final production security review remain outstanding.
