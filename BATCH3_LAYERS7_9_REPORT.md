# Dhanvantari Backend Batch 3 — Layers 7–9

Date: 2026-11-12

## Scope implemented

### Layer 7 — Database and persistence reliability
- Centralized SQLite connection configuration in `database/connection.py`.
- Added bounded SQLite busy timeout, foreign-key enforcement and a configurable synchronous setting.
- WAL mode is opt-in (`DHANVANTARI_SQLITE_WAL=1`) rather than silently changing journal behavior on deployment filesystems.
- Added non-mutating database readiness/integrity diagnostics in `database/health.py`.
- Added explicit SQLite backup support in `database/maintenance.py`.
- Added non-unique composite indexes for type-scoped identity and normalized-name lookup patterns. Existing ambiguous identities are not forcibly deduplicated.
- Repository reads/writes now use the shared connection policy.

### Layer 8 — Security and privacy hardening
- Added optional bearer-token enforcement for API endpoints using `DHANVANTARI_AUTH_REQUIRED=1` or `DHANVANTARI_ENV=production`.
- Production mode and remote binding require `DHANVANTARI_API_TOKEN` with at least 32 characters.
- Bearer tokens are compared using constant-time comparison.
- Added `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` and restrictive `Permissions-Policy` response headers.
- Request logs omit query strings to avoid logging medicine search terms or other user-entered query content.
- Liveness endpoint `/api/health` remains unauthenticated; other API endpoints are protected when auth is enabled.

### Layer 9 — Performance and deployment readiness
- Added a bounded request queue and daemon-thread shutdown behavior to the HTTP server.
- Added a request socket timeout.
- Added `/api/health/ready` to report database readiness without exposing filesystem paths or database contents.
- Added regression tests for DB integrity, backup behavior, auth enforcement and readiness/security behavior.

## Verification in the build environment

- `python -m pytest -q`: **721 passed, 26 subtests passed**.
- `python -m unittest discover -q`: **712 tests OK**.
- Targeted Batch 3 tests plus repository and web tests: **30 passed**.
- Python compilation for changed modules: passed.
- Bundled SQLite database health: `ready`, `integrity=ok`, `schema_ready=true`.

## Important limitations — not a production certification

- This is backend hardening, not a full identity-management system. The bearer token is a single shared service token; there are no user accounts, role-based permissions, token rotation service or per-user audit identity yet.
- TLS termination, WAF/network policy, secret manager integration, rate limiting, request quotas and distributed monitoring must be configured at deployment infrastructure level.
- SQLite encryption at rest is not implemented. Protect the database file and backups with OS/storage encryption and access controls.
- Automated backup scheduling and restore drills remain operational tasks. The backup helper is explicit and does not schedule backups.
- WAL remains opt-in and must be tested on the actual deployment filesystem before enabling.
- Live external source availability was not validated by this test run; DNS/provider availability, credentials, quotas and response drift need environment-level tests.
- Performance tests here are regression tests, not representative production load or stress tests.
- Independent clinical review and regulatory assessment remain outside automated backend verification.

## Configuration

Local development defaults to loopback and does not require authentication. For a controlled protected deployment, configure at minimum:

- `DHANVANTARI_ENV=production`
- `DHANVANTARI_API_TOKEN` with a securely generated value of at least 32 characters
- `DHANVANTARI_HOST=127.0.0.1` behind a TLS-terminating reverse proxy, unless remote binding is deliberately configured

Do not commit tokens or secrets to source control.
