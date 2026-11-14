# Dhanvantari external deployment readiness

## Verified in GitHub Actions

The repository's CI workflow on 2026-11-14 (run #50, commit `1d2e332`) completed successfully and verified:

- Python 3.12 package compilation.
- Complete pytest suite: **811 passed and 66 subtests passed**.
- SQLite schema migration and medicine-profile round trip.
- PostgreSQL 16 migration, JSONB profile round trip and identity lookup.

This is repeatable CI verification using a temporary PostgreSQL 16 service. It is not a hosted-database test, public deployment, load test, or clinical validation.

## Deployment configuration

- Docker image runs the persistent Python HTTP server and static application.
- Hosted use is configured for PostgreSQL through `DATABASE_URL`; SQLite is for local development only.
- `/api/health` is a process health check. `/api/health/ready` checks database readiness and should be used by a host only after a real PostgreSQL URL is configured.
- Remote/production mode requires a 32+ character API token.
- Browser sign-in requires a 12+ character web password and an independent session-signing secret of at least 32 UTF-8 bytes.
- Browser session cookies are HttpOnly, SameSite=Strict and Secure in production/TLS-terminated deployments.
- Browser login throttling is process-local (five failures per client address in the 15-minute window, followed by a 15-minute lockout). A hosting-edge WAF/rate limit is still required for public use and multi-instance deployments.

## Render Blueprint boundary

The checked-in `render.yaml` configures the web service and generated secrets, but deliberately does **not** create a PostgreSQL database. The operator must provision a managed PostgreSQL instance and set its TLS-enabled connection URL as the secret `DATABASE_URL`. The blueprint uses the database readiness endpoint, so the service will not be considered ready until that database is reachable and migrated.

The Render free web-service plan may sleep and does not promise production availability. Do not treat it as a production SLA or store persistent data on an ephemeral service filesystem.

## Remaining before public production

1. Provision and connect a hosted PostgreSQL service; verify TLS and migrations against that exact provider.
2. Configure hosting-edge WAF/rate limiting and trusted-proxy behavior.
3. Verify backup and restore, retention, monitoring, alerting and secret rotation.
4. Run load/concurrency tests and end-to-end tests from the deployment region.
5. Complete authorization policy and privacy/security review for all patient-facing workflows.
6. Complete independent scientific, regulatory and clinical expert validation.

## Release boundary

The code and CI are materially more complete than the original packaging baseline, but **Dhanvantari is not yet publicly deployed or production-certified**. A green CI run establishes software regression checks against controlled test fixtures; it does not establish live source-provider reliability, clinical correctness, regulatory compliance, or hosted operational readiness.
