# Dhanvantari backend cross-check — 2026-11-14

## Scope and evidence checked

This checkpoint was prepared from the live GitHub repository, not from an older local ZIP. It checked the current `main` tree, open pull requests, recent GitHub Actions runs, CI workflow, deployment blueprint, server entry point, database adapter, and existing audit/deployment reports.

## Verified green

- Current `main` commit at audit time: `a587675d1bda463e6db3bf56da3c8920292c9ba7`.
- Main CI run `43618203293`: successful.
- PR #8 head `ea5240b2062a5d89e0fb294277c93747e54c4b34`; CI run `43618310116`: successful.
- Both runs completed package compilation, browser JavaScript syntax validation, full pytest regression, SQLite migration/repository round-trip, and PostgreSQL 16 migration/repository round-trip.
- PostgreSQL support exists in the current source tree: psycopg 3 adapter, PostgreSQL migration path, JSONB profile persistence, and CI service-container integration.
- The repository contains identity resolution, combination-medicine DDI handling, evidence normalization/comparison, clinical safety/dosing workflows, API routes, database persistence, and browser application code. Presence and passing regression tests do not independently prove clinical correctness.

## Open items and release blockers

1. **PR #8 is not merged.** It adds normalized evidence provenance identifiers and conservative repeated-identifier review. Its CI is green, but it remains an open PR. No merge was performed in this audit.
2. **Live external-provider reliability is not established by CI.** The CI workflow tests controlled fixtures and local integrations; it does not prove that RxNorm, PubChem, ChEMBL, RxClass, WHO, openFDA, or DailyMed are reachable or returning current records from the deployment environment. The November 12 audit records DNS failure during its live smoke test.
3. **Hosted database is not verified.** PostgreSQL 16 was exercised in a temporary CI service. The Render blueprint requires an operator-supplied `DATABASE_URL`; the actual hosted database, TLS, migrations, persistence and restore path still need deployment verification.
4. **Security hardening is incomplete for public production.** The server has production bearer-token checks and browser-session controls, but login throttling is process-local. Hosting-edge rate limiting/WAF, trusted-proxy review, authorization policy review, secret rotation and independent security testing remain.
5. **Operations are not production-certified.** Backup/restore drills, monitoring/alerting, realistic load/concurrency tests, deployment-region smoke tests and an operational runbook remain.
6. **Scientific and clinical validation remains separate from software QA.** Automated tests and source-attributed extraction do not validate every medicine fact, dose rule, interaction interpretation or patient workflow. Independent pharmacist/clinician review and source-by-source scientific verification remain necessary.
7. **Catalog-wide validation is incomplete.** The earlier audit specifically verified the bundled acetaminophen sample; it did not certify every medicine/profile in the catalog.

## Documentation consistency issue

Several top-level audit documents are dated November 12 and describe an earlier state (including SQLite-only persistence and older test totals). Later November 14 repository changes and CI runs supersede those statements. The README and historical audit files should be treated as historical checkpoints, not as the current authoritative status. This file is the current cross-check snapshot, not a replacement for the detailed historical reports.

## Bottom line

The backend has a substantial implemented foundation and the latest main/PR CI pipelines are green. It is **not accurate to call the whole backend complete, clinically validated, or production-ready** until the open provenance PR is integrated and the live-provider, hosted-deployment, security/operations, catalog-wide and independent clinical validation items above are closed with evidence.
