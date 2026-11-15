# Dhanvantari release-candidate verification checklist

Date: 2026-11-15  
Target: submission demonstration candidate  
Repository baseline: `main` at `369f985b7123f61f0ef40850c940c18dc48850c9` (before the documentation reconciliation branch).  
Related work: PRs #24–#29 are merged; PR #29 adds conservative catalog support states. The latest verified main run at this checkpoint is CI #178.

## Release boundary

This checklist distinguishes automated repository checks from tests that must be run against the actual deployed instance. A green CI run does not establish clinical validity, live-provider availability, hosted database readiness, or production security. Do not describe the platform as clinically validated or production-certified.

## A. Automated checks (GitHub Actions)

- [x] Python package compilation.
- [x] Browser JavaScript syntax check.
- [x] Full pytest regression suite.
- [x] SQLite migration and profile persistence round trip.
- [x] PostgreSQL 16 migration, JSONB persistence and identity lookup.
- [x] Record the exact commit SHA, run number, conclusion and test totals.
- [x] Re-run after the latest merged code change: main CI #178 passed. Re-run again after any subsequent code change.

## B. Deployment configuration

- [ ] Provision a managed PostgreSQL database; the Render blueprint does not create one.
- [ ] Set a TLS-enabled PostgreSQL `DATABASE_URL` in the hosting environment.
- [ ] Confirm generated API token, web password and session-signing secret are present and meet the documented minimum lengths.
- [ ] Confirm the host reaches `/api/health/ready` only after the database is reachable and migrations have completed.
- [ ] Confirm HTTPS/TLS termination and secure session cookies.
- [ ] Configure hosting-edge rate limiting/WAF; process-local throttling is not sufficient for multi-instance public use.
- [ ] Confirm logs do not expose credentials, tokens or patient-identifiable data.

## C. Browser smoke test (actual deployed URL)

Run in a private/incognito browser session and record the URL, timestamp, browser and result.

- [ ] Landing page loads without console errors.
- [ ] Login succeeds with the configured web password.
- [ ] Invalid login is rejected and throttling behaves as expected.
- [ ] Search for `paracetamol` resolves to the canonical display identity.
- [ ] Search for `acetaminophen` resolves to the same ingredient identity/synonym.
- [ ] Search for `ibuprofen` opens the expected medicine profile.
- [ ] Profile sections render without blank-page or uncaught JavaScript errors.
- [ ] Evidence source names, retrieval status and missing/unknown states are visible.
- [ ] ADMET and special-population gaps are not presented as negative findings or safety clearance.
- [ ] Refresh and direct navigation behave correctly after login.
- [ ] Logout invalidates the browser session.
- [ ] Mobile-width layout remains usable.

## D. API and persistence smoke test

- [ ] `GET /api/health` returns process health.
- [ ] `GET /api/health/ready` returns ready only with the configured database.
- [ ] Authenticated API requests succeed; unauthenticated protected requests are rejected.
- [ ] Medicine identity/profile API returns the expected canonical identity and source metadata.
- [ ] A synthetic test profile can be persisted and retrieved from the hosted PostgreSQL database.
- [ ] Restart/redeploy does not lose persisted data.
- [ ] Backup and restore are tested before any real user data is stored.

## E. Scientific and clinical evidence presentation

- [x] Do not quote the pre-PR #28/#29 profile inventory as current until the read-only catalog audit is regenerated on the exact release commit.
- [x] Source-backed ADME/PK and PubChem toxicology records may be organized into ADMET evidence domains; prediction status remains `not_assessed` and no clinical hazard conclusion is inferred.
- [x] Catalog support states remain conservative: `partial_profile`, `dataset_only`, `ambiguous_identity`; `complete_profile` is not assigned by structural inventory.
- [ ] Missing or failed source retrieval remains visible as unknown/incomplete.
- [ ] Product-specific label claims retain strength, formulation, route, jurisdiction and label identifier.
- [ ] No patient-specific dosing or treatment recommendation is demonstrated as an autonomous recommendation.
- [ ] Independent pharmacist/clinician review is explicitly listed as not completed unless a signed review is available.

## F. Final submission decision

Submission demonstration may proceed only after the actual browser/API smoke tests above have been run and their results recorded. If hosted PostgreSQL, authentication, TLS, or core browser workflows fail, use a local controlled demonstration and disclose the limitation rather than representing the hosted deployment as operational.

### Test record

| Field | Record |
|---|---|
| Tested commit SHA | `369f985b7123f61f0ef40850c940c18dc48850c9` |
| CI run URL / number | [Dhanvantari CI #178](https://github.com/coolcaptain799/Dhanvantari/actions/runs/43722765468) — success |
| Automated test totals | 928 tests passed and 78 subtests passed; SQLite and PostgreSQL integration checks passed |
| Automated checks | Python package compilation: passed; browser JavaScript syntax: passed; SQLite migration/persistence: passed; PostgreSQL 16 migration/JSONB persistence/identity lookup integration: passed |
| CI timestamp | 2026-11-15 14:10 UTC (19:40 IST) |
| Deployed URL | Not tested — no deployed URL/account access supplied |
| Browser/device | Not tested against a live deployment |
| Browser smoke test | Pending live deployment access |
| API/database test | CI PostgreSQL/SQLite integration passed; hosted API/database smoke test pending |
| Known failures / limitations | Live hosting secrets, managed PostgreSQL configuration, HTTPS/session cookies, edge WAF/rate limits, live browser/API smoke tests, backup/restore and independent pharmacist/clinician review remain unverified |
| Reviewer | Automated CI only; independent clinical reviewer not recorded |
