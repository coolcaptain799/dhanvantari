# Dhanvantari release-candidate verification checklist

Date: 2026-11-15  
Target: submission demonstration candidate  
Repository baseline: `main` at `6ea28f6b53a2f28039b2189ec58981cc73bfc4d8`  
Related work: PR #18 (source review; CI run #139 passed, PR remains open) and PR #19 (ADME context comparison correction; CI run #143 passed, PR remains open).

## Release boundary

This checklist distinguishes automated repository checks from tests that must be run against the actual deployed instance. A green CI run does not establish clinical validity, live-provider availability, hosted database readiness, or production security. Do not describe the platform as clinically validated or production-certified.

## A. Automated checks (GitHub Actions)

- [x] Python package compilation.
- [x] Browser JavaScript syntax check.
- [x] Full pytest regression suite.
- [x] SQLite migration and profile persistence round trip.
- [x] PostgreSQL 16 migration, JSONB persistence and identity lookup.
- [x] Record the exact commit SHA, run number, conclusion and test totals.
- [ ] Re-run after the final code change; do not reuse an earlier commit's green result.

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

- [ ] Profile count is reported as two structurally valid profiles in the latest audited inventory; do not count dataset-only PubChem files as complete profiles.
- [ ] PubChem ADME annotations remain distinct from clinically assessed ADMET.
- [ ] Missing or failed source retrieval remains visible as unknown/incomplete.
- [ ] Product-specific label claims retain strength, formulation, route, jurisdiction and label identifier.
- [ ] No patient-specific dosing or treatment recommendation is demonstrated as an autonomous recommendation.
- [ ] Independent pharmacist/clinician review is explicitly listed as not completed unless a signed review is available.

## F. Final submission decision

Submission demonstration may proceed only after the actual browser/API smoke tests above have been run and their results recorded. If hosted PostgreSQL, authentication, TLS, or core browser workflows fail, use a local controlled demonstration and disclose the limitation rather than representing the hosted deployment as operational.

### Test record

| Field | Record |
|---|---|
| Tested commit SHA | `205f03b98b184b7dc190a4e10330e728ac35e3b1` |
| CI run URL / number | [Dhanvantari CI #143](https://github.com/coolcaptain799/Dhanvantari/actions/runs/43709068190) — success |
| Automated test totals | `pytest`: 901 passed, 78 subtests passed in 12.46s; PostgreSQL integration: 1 passed; SQLite migration/profile round trip: passed |
| Automated checks | Python package compilation: passed; browser JavaScript syntax: passed; SQLite migration/persistence: passed; PostgreSQL 16 migration/JSONB persistence/identity lookup integration: passed |
| CI timestamp | 2026-11-15 11:28 UTC (16:58 IST) |
| Deployed URL | Not tested — no deployed URL/account access supplied |
| Browser/device | Not tested against a live deployment |
| Browser smoke test | Pending live deployment access |
| API/database test | CI PostgreSQL/SQLite integration passed; hosted API/database smoke test pending |
| Known failures / limitations | Live hosting secrets, managed PostgreSQL configuration, HTTPS/session cookies, edge WAF/rate limits, live browser/API smoke tests, backup/restore and independent pharmacist/clinician review remain unverified |
| Reviewer | Automated CI only; independent clinical reviewer not recorded |
