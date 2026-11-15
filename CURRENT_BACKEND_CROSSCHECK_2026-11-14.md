# Dhanvantari backend cross-check — 2026-11-14

## Scope and evidence checked

This checkpoint was prepared from the live GitHub repository, not from an older local ZIP. It checked the current `main` tree, open pull requests, recent GitHub Actions runs, CI workflow, deployment blueprint, server entry point, database adapter, and existing audit/deployment reports.

## Verified green

- Original audit snapshot: `a587675d1bda463e6db3bf56da3c8920292c9ba7`.
- Updated `main` after PR #8 merge: `a5cc485e18867e7d530d9e71b9a9b25b2ee01bc0`.
- Main CI run `43620288850` on the post-merge SHA: successful.
- PR #8 was merged on 2026-11-14; its provenance changes are now part of `main`.
- The verified CI checks include package compilation, browser JavaScript syntax validation, full pytest regression, SQLite migration/repository round-trip, and PostgreSQL 16 migration/repository round-trip.
- PostgreSQL support exists in the current source tree: psycopg 3 adapter, PostgreSQL migration path, JSONB profile persistence, and CI service-container integration.
- The repository contains identity resolution, combination-medicine DDI handling, evidence normalization/comparison, clinical safety/dosing workflows, API routes, database persistence, and browser application code. Presence and passing regression tests do not independently prove clinical correctness.

## Open items and release blockers

1. **PR #8 is merged.** Its normalized evidence provenance identifiers and conservative repeated-identifier review are included in the current `main` commit. The original statement that it was unmerged was accurate only at the time of the first audit and is superseded.
2. **Live external-provider reliability is not established by CI.** The CI workflow tests controlled fixtures and local integrations; it does not prove that RxNorm, PubChem, ChEMBL, RxClass, WHO, openFDA, or DailyMed are reachable or returning current records from the deployment environment. The November 12 audit records DNS failure during its live smoke test.
3. **Hosted database is not verified.** PostgreSQL 16 was exercised in a temporary CI service. The Render blueprint requires an operator-supplied `DATABASE_URL`; the actual hosted database, TLS, migrations, persistence and restore path still need deployment verification.
4. **Security hardening is incomplete for public production.** The server has production bearer-token checks and browser-session controls, but login throttling is process-local. Hosting-edge rate limiting/WAF, trusted-proxy review, authorization policy review, secret rotation and independent security testing remain.
5. **Operations are not production-certified.** Backup/restore drills, monitoring/alerting, realistic load/concurrency tests, deployment-region smoke tests and an operational runbook remain.
6. **Scientific and clinical validation remains separate from software QA.** Automated tests and source-attributed extraction do not validate every medicine fact, dose rule, interaction interpretation or patient workflow. Independent pharmacist/clinician review and source-by-source scientific verification remain necessary.
7. **Catalog-wide validation is incomplete.** The earlier audit specifically verified the bundled acetaminophen sample; it did not certify every medicine/profile in the catalog.

## Documentation consistency issue

Several top-level audit documents are dated November 12 and describe an earlier state (including SQLite-only persistence and older test totals). Later November 14 repository changes and CI runs supersede those statements. The README and historical audit files should be treated as historical checkpoints, not as the current authoritative status. This file is the current cross-check snapshot, not a replacement for the detailed historical reports.

## Bottom line

The backend has a substantial implemented foundation. PR #14 and PR #16 add conservative ADME species/population context safeguards; PR #16 CI run #135 passed before merge. The post-merge main CI must be checked separately. It is **not accurate to call the whole backend complete, clinically validated, or production-ready** until live-provider, hosted-deployment, security/operations, catalog-wide and independent clinical validation items above are closed with evidence.


## Combined follow-up audit — 2026-11-15

A focused cross-layer review of the current repository inspected the evidence inventory, catalog audit, profile schema, aggregation path, HTTP serialization and browser presentation.

### Correction identified and implemented in the follow-up branch

- The PubChem dataset inventory previously calculated `record_count` using the number of top-level JSON keys. A standard PUG-View response usually has wrapper keys such as `Record` and `InformationList`; counting those keys incorrectly reported two records for a single compound.
- The audit now counts actual entries under `Record`: one for a single record object, the list length for a record array, and zero when no record object is present.
- Regression coverage was added for both a single-record response and a two-record array.
- This correction changes audit reporting only. It does not alter scientific values, create profiles, or claim clinical validity.

### Cross-layer checks still required before release

| Area | What the repository currently supports | What is not established |
|---|---|---|
| Evidence provenance | Structured evidence records, source attribution, identifier normalization and duplicate-review groups | Whether each scientific claim is correct, current, applicable and independent |
| Scientific domains | Evidence collection and domain classification across pharmacology, PK, ADME, interactions and safety | Source-by-source verification of every fact and unit/context |
| Clinical safety and dosing | Label-derived safety/dosing extraction, DDI workflows and explicit missing-evidence states | Independent pharmacist review of all interpretations and dose rules |
| Catalog integrity | Read-only inventory of profile JSON, SQLite profiles, dataset files and identity mismatches | Complete validation of all dynamically resolvable medicines and all hosted records |
| API and frontend | Strict JSON serialization, evidence/provenance panels and explicit educational-use limitations | Live deployed browser/API smoke test against real provider responses |
| Operations/security | Production-oriented auth/session controls and CI database round trips | Hosted DB, edge rate limiting, restore drill, monitoring, load and independent security review |

### Release interpretation

A structurally valid profile is not necessarily scientifically verified. A successful source retrieval is not necessarily evidence that the source contains a relevant fact. A missing field is unknown, not a negative finding. A pairwise DDI result is not a patient-specific prescribing recommendation. The website should display these distinctions consistently and must not use a global "clinically verified" badge unless an auditable expert-review process has actually approved the relevant claim/profile.
