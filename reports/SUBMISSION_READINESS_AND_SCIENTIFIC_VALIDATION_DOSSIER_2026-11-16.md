# Dhanvantari submission readiness and scientific validation dossier

**Prepared:** 2026-11-16  
**Repository:** `coolcaptain799/Dhanvantari`  
**Purpose:** Honest technical and scientific status for a project submission. This dossier is not a clinical validation certificate.

## 1. Executive description

Dhanvantari is an educational and research-oriented medicine information platform. It resolves medicine identity, retrieves and organizes scientific and regulatory evidence from external sources, and presents source-linked information across medicine classification, pharmacology, pharmacokinetics/ADME, safety-label content and interaction evidence.

Its central design principle is that evidence must remain traceable and uncertainty must remain visible. Missing, ambiguous, failed or unassessed information must not be translated into a negative clinical finding or a statement of safety.

## 2. Implemented technical foundation

The repository contains:
- Medicine identity and synonym resolution, including ingredient/product scope controls.
- Source adapters/integration for RxNorm, PubChem, ChEMBL, RxClass, WHO ATC/DDD, openFDA and DailyMed.
- Evidence normalization that retains original values, units, structural paths and source references.
- Source status and sanitized failure classification, including retryability where available.
- PK/ADME evidence organization and conservative ADMET evidence mapping.
- HTTP API and SQLite/PostgreSQL persistence support.
- Browser medicine explorer with molecular structure viewing, evidence coverage, pharmacology, PK/ADME, safety-label and interaction evidence surfaces.
- Automated regression, API contract, security-boundary and database integration checks.

Recent merged engineering work includes PRs #21–#53. PR #54 proposes a presentation-only animated hero enhancement and must not be described as merged until its CI and merge status are confirmed.

## 3. Catalogue and scientific evidence status

The latest documented catalogue audit identifies **two structurally valid medicine profiles**:
- Paracetamol (stored synonym: acetaminophen; canonical user-facing name: paracetamol).
- Ibuprofen.

The audit separately identifies PubChem ADME dataset files; these are datasets, not complete medicine profiles.

For the two profiles in that documented inventory:
- ADMET assessment status is `not_assessed`.
- Pregnancy, lactation, paediatric, geriatric, renal and hepatic domains are unassessed.
- Source retrieval and software behavior have regression coverage, but claim-by-claim scientific correctness has not been independently established for the entire catalogue.

The companion scientific source review records limited source-level review of selected FDA/DailyMed material for paracetamol/acetaminophen and ibuprofen. The reviewed labels are product-, strength-, formulation- and jurisdiction-specific. They do not constitute complete monographs or independent pharmacist/clinician sign-off.

## 4. Validation performed versus validation pending

### Software/engineering verification

The repository's GitHub Actions pipeline has included:
- Python compilation and regression suite.
- Browser JavaScript syntax checks.
- SQLite migration and persistence round-trip tests.
- PostgreSQL 16 migration, JSONB persistence and identity lookup integration tests.
- API response contract tests for complete, partial, unresolved and provider-failure cases.
- Regression tests for sanitized provider errors, identity gates, evidence provenance and source failure classification.

The latest merged PR sequence (#21–#53) passed its recorded CI checks. CI verifies software behavior against tests; it does not certify scientific accuracy, clinical utility or hosted production operation.

### Independent validation still required

The following are not completed or evidenced as signed independent reviews:
1. Pharmacist/clinician claim-level review for each release medicine profile.
2. Clinical review of high-risk workflows, including interaction and dosing evidence presentation.
3. Full source-to-claim reconciliation across all displayed records.
4. Endpoint-specific ADMET assessment with validated methods, model provenance and applicability domains.
5. Review of all six special-population domains for each medicine/product scope.
6. Regulatory, privacy and security review appropriate to the intended use and jurisdiction.
7. Live hosted PostgreSQL, authentication, HTTPS, browser/API smoke, backup/restore and monitoring verification.

## 5. Claims suitable for a project submission

The following claims are supported by the current repository documentation and implementation:
- Dhanvantari is an evidence-oriented medicine information and research/education platform.
- It integrates multiple medicine and regulatory data sources.
- It preserves source provenance and distinguishes missing/ambiguous evidence from positive findings.
- It has a substantial tested backend and a browser-based medicine explorer.
- It is designed to make medicine information and its supporting evidence easier to inspect.

## 6. Claims that must not be made

Do not describe Dhanvantari as:
- Clinically validated, clinically approved or independently pharmacist/clinician certified.
- A complete or universal medicine database.
- A validated ADMET prediction platform.
- An autonomous prescribing or patient-specific treatment recommendation system.
- Production-certified or fully operational in a hosted environment based only on CI results.

## 7. Demonstration guidance

For a controlled demonstration:
1. Search `paracetamol` and show that canonical identity naming is retained while acetaminophen is treated as a synonym.
2. Open the medicine profile and explain identity, classification and available molecular information.
3. Show source retrieval status and provenance; distinguish successful retrieval from scientific validation.
4. Explain PK/ADME evidence only with its supplied source context.
5. Show ADMET and special-population unknown/unassessed states rather than implying safety.
6. Demonstrate the interaction evidence interface as an evidence retrieval/review aid, not a safety clearance.
7. Use synthetic or de-identified examples only.

## 8. Release statement

**Current status:** Engineering demonstration candidate; scientific and clinical validation incomplete.

A qualified independent pharmacist/clinician must review the relevant claims and workflows, record reviewer identity, qualifications, date, scope, findings and sign-off before the product or any profile is called clinically validated. Deployment and operational controls must be verified separately on the actual hosted release.

**Interpretation rule:** Missing evidence means unknown. A successful software test means the tested software behavior passed. Neither is equivalent to clinical validation.
