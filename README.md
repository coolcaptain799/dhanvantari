# Dhanvantari — Canonical Working Baseline

> **Current engineering checkpoint (2026-11-15):** Main includes the evidence-led medicine experience (PRs #24–#28) and conservative medicine-catalog support-state audit (PR #29). The latest verified main CI run is [#178](https://github.com/coolcaptain799/Dhanvantari/actions/runs/43722765468): 928 tests and 78 subtests passed, including Python compilation, browser JavaScript syntax, SQLite persistence/migrations and PostgreSQL 16 integration. These results establish automated software checks only—not hosted deployment, complete medicine coverage, clinical validation or production certification.

This repository is the canonical Dhanvantari application source. Historical packaging and milestone notes below are retained for traceability; they are not the current release status.
This package is the cleaned source-code baseline selected from `medicine_ai(4).zip` on 2026-11-08.

## Important status

- This is the selected development baseline, not a claim of production readiness.
- The original source files and tests are retained.
- Virtual environments, Python bytecode, and test caches are excluded so the archive is portable.
- No application logic was intentionally changed while preparing this package.
- The previously reported 196/196 test result was obtained in an isolated Python 3.13.5 environment. Verify again in your local target environment before development.

## Windows setup

Open PowerShell in this folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m unittest discover -v
python tools\verify_safety.py
```

The automated GitHub Actions baseline currently uses Python 3.12. Keep local verification on Python 3.12 for parity. Do not copy a virtual environment from another machine.

## Development rules

1. Keep this folder as the canonical development copy.
2. Preserve a separate untouched backup.
3. Make one bounded change at a time.
4. Run targeted tests, then the full regression suite.
5. Validate scientific facts against source documents; passing unit tests alone does not establish scientific correctness.
6. Never commit API keys, credentials, or local environment files.

## Current audit caveats

Live external API reliability, full scientific correctness, and production deployment readiness have not been established by this packaging step.


## Historical milestone — Step 5.15

Patient Context Intelligence was introduced as an on-demand evidence-matching operation:

- Engine: `engine/patient_context_intelligence.py`
- API: `POST /api/patient-context/assess`
- Documentation: `STEP5_15_PATIENT_CONTEXT_INTELLIGENCE.md`
- Patient context is not persisted in medicine profiles or the database.
- The feature surfaces matching label evidence; it does not calculate patient risk, diagnose, or recommend doses.

Use synthetic/de-identified context only. The local development server is not production-ready and has no authentication.

### Step 5.16 — Clinical Dosing & Regimen Evidence Intelligence

Added provenance-preserving DailyMed/openFDA dosage, formulation, route, population, renal and hepatic label evidence. The existing patient-context assessment now returns contextual dosing evidence and flags potential source-language conflicts for review. No patient-specific regimen or dose adjustment is calculated. See `STEP5_16_CLINICAL_DOSING_INTELLIGENCE.md`.


## Step 5.17 — Clinical Dose Rule Validation & Calculation Intelligence

Adds strict validation for externally reviewed structured dose rules and on-demand arithmetic previews through `/api/dosing/rule/validate` and `/api/dosing/calculate-preview`. Calculation requires explicit source verification and clinician approval, exact indication/route/formulation scope, and required patient inputs. The engine blocks maximum-limit exceedances and does not infer renal/hepatic adjustments, convert units, or issue prescriptions. See `STEP5_17_DOSE_RULE_VALIDATION_CALCULATION.md`.

## Step 5.18 — Clinical Regimen Consistency & Safety Guard

Adds `POST /api/regimen/safety-assess` for conservative checks over a supplied regimen and explicit structured safety/DDI evidence. Detects duplicate active ingredients and surfaces active, ingredient-matched label evidence for clinical review. Results are not persisted; absence of findings is not a safety determination. See `STEP5_18_REGIMEN_CONSISTENCY_SAFETY_GUARD.md`.

## Steps 5.19–5.21 — Medication Reconciliation & Unified Patient Medication Safety

Delivered as one integrated batch:
- Step 5.19: `POST /api/medications/reconcile` validates a supplied de-identified medication list and flags lexical duplicate active ingredients/date-status inconsistencies.
- Step 5.20: `POST /api/medications/timeline` creates a bounded medication event timeline and surfaces same-text ingredient exposure overlaps.
- Step 5.21: `POST /api/patient-medication-safety/assess` orchestrates reconciliation, existing regimen safety evidence, optional timeline and de-identified patient-context summary.

All three operations are on-demand and non-persistent. Matching is lexical, not verified molecular identity. Missing evidence or no findings is not a safety clearance. The local server has no authentication; use synthetic/de-identified test data only.

## Steps 5.22–5.24 — Medication evidence, monitoring and workflow traceability

- Step 5.22: `POST /api/medications/evidence-quality` checks supplied evidence linkage and source/scope metadata; it does not authenticate evidence or establish clinical truth.
- Step 5.23: `POST /api/medications/monitoring` tracks explicitly supplied monitoring items and due/completed dates; it never invents tests or intervals.
- Step 5.24: `POST /api/clinical-workflow/assess` combines reconciliation, evidence quality and monitoring into a deterministic, non-persistent review envelope.
- All new endpoints reject unsupported request fields and return non-persistent results. Use synthetic/de-identified records with the unauthenticated development server.

## Steps 5.25–5.30 — Evidence Coverage, Explainability & Unified Intelligence

The final batch adds evidence-domain coverage accounting, explainable review signals, explicit medication/evidence relationship graphing, structural QA, and a unified non-persistent assessment endpoint (`POST /api/clinical-intelligence/assess`). See `STEP5_25_EVIDENCE_COVERAGE.md` through `STEP5_30_UNIFIED_INTELLIGENCE_INTEGRATION.md` for scope and limitations. These are structured decision-support and traceability layers, not autonomous prescribing or clinical safety clearance.


## Current canonical baseline — Step 5.30 (2026-11-11)

The current package includes development milestones through Step 5.30. See `STEP5_25_EVIDENCE_COVERAGE.md` through `STEP5_30_UNIFIED_INTELLIGENCE_INTEGRATION.md` and `FULL_AUDIT_CATEGORIES_1_TO_5.md` for the latest scope and bounded audit results. The Step 5.30 milestone and automated test results do not establish clinical validation or production readiness.


## Backend audit checkpoint — 2026-11-12

The current audited source tree includes structural evidence serialization fixes, strict JSON response handling, default loopback-only HTTP binding, and regression coverage for the bundled acetaminophen profile. See `BACKEND_AUDIT_2026-11-12.md` for the exact test results, remaining backend work, and limitations.

For a fresh local setup, initialize the configured database schema with `python -m database.migrate` before starting the server. SQLite is the zero-configuration development backend; a psycopg 3 PostgreSQL adapter and PostgreSQL 16 CI integration test are now present. The latest successful CI run (commit `61c800943bba7a6159e1e08e418319b6ee9aab95`) reports 804 passed and 66 subtests passed, with SQLite migration/round-trip and PostgreSQL 16 migration/JSONB round-trip/identity lookup all passing. This verifies a temporary CI database, not a hosted production database. The server enforces bearer-token authentication when production mode is enabled and requires a 32+ character token before remote binding. This is a baseline control, not a complete production security review; authorization granularity, rate limiting, backups, monitoring and hosted deployment validation remain outstanding.


## Engineering checkpoint — 2026-11-14

The current repository has advanced beyond the historical Step 5.30 baseline above. The current GitHub Actions workflow runs the full regression suite plus SQLite and PostgreSQL 16 integration checks. Verified run #50 (commit `1d2e332`) completed with 811 tests and 66 subtests passing, including PostgreSQL 16 migration/JSONB persistence/identity lookup. Subsequent commits are extending browser authentication and deployment hardening; consult the latest Actions run and `DEPLOYMENT_FREE_TIER_READINESS.md` for the current release boundary. CI success is not a claim of public deployment or clinical validation.

## Deployment and scientific validation handoff — 2026-11-15

For the current Render deployment procedure, external PostgreSQL configuration, free-tier caveats and post-deploy smoke tests, see [DEPLOYMENT_HANDOFF_RENDER_2026-11-15.md](DEPLOYMENT_HANDOFF_RENDER_2026-11-15.md). For the domain-by-domain scientific and clinical gap register, see [reports/CLINICAL_SCIENTIFIC_VALIDATION_MATRIX_2026-11-15.md](reports/CLINICAL_SCIENTIFIC_VALIDATION_MATRIX_2026-11-15.md) and the [source-grounded paracetamol/acetaminophen and ibuprofen review](reports/SCIENTIFIC_SOURCE_REVIEW_ACETAMINOPHEN_IBUPROFEN_2026-11-15.md).

The latest structural inventory snapshot must be regenerated after PR #28–#29 before quoting current counts. The ADMET mapper now organizes existing source-backed PK and PubChem toxicology evidence into ADMET domains, but deliberately leaves computational prediction status as `not_assessed`; evidence mapping is not an ADMET prediction or clinical hazard assessment. The catalog audit distinguishes `partial_profile`, `dataset_only` and `ambiguous_identity`; it never assigns `complete_profile` or claims universal medicine coverage. See [the living product-gap audit](reports/PRODUCT_GAP_AUDIT_2026-11-15.md) and [release verification checklist](reports/RELEASE_CANDIDATE_VERIFICATION_CHECKLIST_2026-11-15.md). Hosted Render health, hosted PostgreSQL persistence, browser smoke tests, backup/restore, edge security controls and independent pharmacist/clinical review remain operator/reviewer gates. Use synthetic/de-identified data only; do not describe the platform as clinically validated or production-certified.

