# Dhanvantari product-gap audit — 2026-11-15

## Why this audit exists

The Render deployment proves that the current application can be served publicly. It does not prove that the deployed product delivers the original Dhanvantari experience. This audit separates the existing foundation from missing product capabilities.

## Repository facts at the audit point

- The repository has a substantial medicine aggregation backend, identity resolution, source adapters, PK/PD and ADME modules, evidence provenance, safety/interaction workflows, PostgreSQL support and a browser application.
- The current browser application was a compact static profile page. It rendered identity/classification, a molecular viewer only when a valid SDF record was returned, domain coverage, short ADME summaries, a mechanism summary, safety/dosing evidence, interactions and a raw-record disclosure.
- The molecular viewer could remain visually empty when no SDF record was available; the UI did not provide an explanatory in-panel fallback.
- The footer still said “LOCAL DEVELOPMENT BUILD” even when served from the hosted deployment.
- The latest submission-readiness inventory in the repository records two structurally valid full profiles (acetaminophen and ibuprofen), plus eight PubChem ADME dataset-only records. Dataset-only files are not complete medicine profiles.
- That inventory reports ADMET as not assessed for both full profiles and six special-population domains as not assessed. This must not be represented as complete ADMET coverage.
- CI regression success is software-quality evidence, not independent scientific or clinical validation.

## Work started in PR #24

The browser experience is being extended with:
- a molecular and physicochemical descriptor panel;
- an explicit pharmacodynamics/mechanism section;
- a user-controlled six-stage oral-medicine teaching journey;
- medicine-specific evidence text shown alongside the selected journey step;
- PK parameter cards and evidence markers;
- ADMET domain visibility;
- explicit empty states when structure or evidence is missing;
- a truthful “live demonstration / not clinically validated” disclosure.

The oral journey is an educational schematic. It does not claim that every medicine is oral, that every stage applies to every formulation, or that the animation predicts an individual's pharmacokinetics. The application must not fabricate a plasma concentration-time curve from narrative text.

## Product completion work still required

### 1. Universal medicine resolution and coverage
- Test generic names, synonyms, brands, salts, strengths, dosage forms and combination products.
- Resolve identity before joining scientific evidence.
- Add an explicit support state for each drug: complete profile, partial profile, dataset-only, ambiguous identity or no verified source record.
- Do not claim “every drug” is supported until coverage is measured against a defined medicine catalogue and live source retrieval is tested.

### 2. Scientific profile depth
- Populate formula, molecular weight, structure identifiers, physical and physicochemical properties with units and provenance.
- Separate experimental ADME/ADMET observations, regulatory-label statements and computational predictions.
- Preserve species, population, route, formulation, dose, assay and model context.
- Keep missing and unassessed fields explicit.
- Add claim-level provenance and source links to user-visible values.

### 3. Visual scientific learning
- Replace placeholder molecular display with verified 2D/3D structure rendering and an explicit source/coordinate status.
- Build evidence-linked mechanism/pathway visualizations at molecular, cellular, tissue and organ scales only when supported.
- Improve the oral journey into a route-aware, formulation-aware teaching sequence. For non-oral medicines, select an appropriate route or state that the pathway is not available.
- Add PK plots only from coherent source-linked numeric observations (e.g. concentration/time data or clearly contextualized published parameters). Never invent curves or patient-specific predictions.
- Distinguish educational schematics from quantitative simulations.

### 4. Validation and release
- Add browser-level tests for interactions, mobile layout, missing-data states, structure fallbacks and route variants.
- Test multiple real medicines and combination products end-to-end against the deployed PostgreSQL-backed service.
- Verify Render health/readiness, database migrations, persistence, restart recovery and external source status.
- Complete independent pharmacist/clinical review, privacy/security review, backup/restore and operational controls before any clinical-use claim.

## Acceptance criteria

A feature is not complete merely because a code path or section exists. It is complete only when:
1. the deployed UI renders it;
2. its data are traceable to a named source and the relevant context;
3. missing evidence is clearly represented;
4. browser and backend regression tests pass;
5. at least one relevant end-to-end medicine example is verified;
6. no unsupported clinical or universal-coverage claim is made.

## Release boundary

Dhanvantari remains an educational and research information platform. It is not clinically validated and must not be presented as a medical device, prescribing authority or patient-specific treatment system. Use synthetic/de-identified data in demonstrations until the relevant reviews and operational controls are complete.

This audit is a living release checklist and must be updated with test run IDs and hosted smoke-test evidence as work closes.
