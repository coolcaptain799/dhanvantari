# Scientific and clinical validation matrix — Dhanvantari
Date: 2026-11-15
Scope: repository-backed release audit of the current catalogue snapshot and implemented evidence domains. This is a gap register, not an assertion of clinical validation.

## Executive finding

The current committed inventory records **2 structurally valid active-ingredient profiles**: acetaminophen (RxNorm 161; user-facing canonical display should be paracetamol) and ibuprofen (RxNorm 5640). It separately records **10 PubChem ADME dataset files**; these are source datasets, not 10 complete medicine profiles. The inventory says both profiles have ADMET marked `not_assessed` and all six configured special-population domains unassessed: pregnancy, lactation, paediatric, geriatric, renal and hepatic.

The engine contains substantial identity, source aggregation, pharmacology, ADME, clinical-label, DDI, dosing, reconciliation and explainability modules. The CI suite verifies software behavior and selected fixtures; it does not establish that every returned scientific claim is correct, current, clinically applicable or complete.

## Domain-by-domain status

| Domain | Implemented capability / evidence sources | Current validation status | Required closure evidence |
|---|---|---|---|
| Medicine identity and synonyms | RxNorm identity resolver; canonical ingredient/product scopes | Software regression coverage exists; only two complete profiles in latest inventory | Validate each alias, salt, strength, route, dosage form, combination and product mapping against authoritative RxNorm/label evidence |
| Chemical identity / structure | PubChem CID, molecular structure and RDKit-derived descriptors | Retrieval/structure tooling exists; not a universal structure-confirmation sign-off | Confirm exact active moiety, stereochemistry, salts, solvates, mixtures and structure-to-RxNorm crosswalk; retain CID and structure provenance |
| Classification | RxClass and WHO ATC/DDD integration | Integration tests exist; classification accuracy not independently reviewed catalogue-wide | Confirm ingredient/product scope, current ATC version and WHO DDD context; never present DDD as a prescribed dose |
| Mechanism of action (MoA) | DailyMed narrative and ChEMBL mechanism/target evidence | Source aggregation exists; complete mechanism for both profiles not established | Separate regulatory narrative, experimental target data and inferred mechanism; retain target, assay, species, potency, confidence and source |
| Pharmacodynamics | ChEMBL bioactivity and label pharmacology | Software tests exist; no independent claim-by-claim review | Check target, assay type, units, potency, organism, endpoint and clinical relevance; avoid translating in-vitro activity into clinical efficacy |
| Pharmacokinetics / ADME | DailyMed extraction, PubChem annotations, source-specific evidence and context-aware comparison | PR #19 adds regression-tested context guards; source numeric values are not fully validated | For every value capture population/species, route, formulation, dose, fed/fasted condition, study design, units, source identifier and date; reject incomparable contexts |
| ADMET | Physicochemical/toxicology annotations and ADME data plumbing | **Not assessed in both complete profiles** in the latest inventory | Define endpoint-specific assessment and validated model/source provenance; separate measured, regulatory, calculated and predicted evidence; independent domain review |
| Clinical safety / label warnings | DailyMed and openFDA label sections: boxed warnings, contraindications, warnings, adverse reactions, overdose | Retrieval/status semantics and synthetic mapping tests exist; no full label-to-profile clinical reconciliation | Match exact product label/set ID/NDC, jurisdiction, strength, route, label date and section; review contradictions and source failures |
| Drug–drug interactions | Identity-gated pair retrieval, DDI evidence attribution, confidence, reconciliation and combination analysis modules | Automated software tests exist; comprehensive clinical performance not established | Validate positive/negative/unknown test pairs against authoritative labels and curated DDI references; check directionality, mechanism, severity, evidence strength and ingredient matching |
| Dosing / regimen evidence | DailyMed/openFDA dose text extraction, structured rule validation, arithmetic preview guards | Extraction/validation code exists; not an approved dosing engine | Validate each rule against exact product/indication/route/population/renal-hepatic context; clinician sign-off; no autonomous patient-specific dose recommendation |
| Special populations | Pregnancy, lactation, paediatric, geriatric, renal and hepatic evidence extraction | **All six domains are unassessed in both profiles** in latest inventory | Source-specific population evidence and applicability review for each profile; preserve gestational age, age/weight, organ-function and formulation context |
| Toxicology / overdose | PubChem annotations and regulatory label overdose/toxicology sections | Retrieval exists; no complete toxicology validation | Verify dose/exposure thresholds, species, route, duration, endpoint and source; no individual risk estimate from descriptors alone |
| Evidence provenance / source quality | Source registry, evidence records, retrieval states and source lineage | Automated regression coverage exists | Ensure each displayed claim retains source URL/ID, retrieval time, version, exact section, extraction method and claim scope; detect duplicate label lineage |
| Clinical workflow / patient-context features | Reconciliation, timeline, evidence quality, monitoring and explainability endpoints | Deterministic software behavior can be tested; no clinical utility validation | Use synthetic/de-identified scenarios; measure false positives/negatives with clinical reviewers; keep non-persistent and non-prescriptive boundaries |
| API / persistence | HTTP API, authentication controls, SQLite and PostgreSQL adapters | CI #144 passed: 901 tests, 78 subtests; SQLite round-trip and PostgreSQL 16 integration passed | Run hosted API/auth/DB smoke tests, migration, restart persistence and backup/restore against the actual deployment |
| Security / privacy | Production token gate, browser session cookie and login throttling | Baseline controls present; production security review incomplete | External security review, authorization matrix, proxy-aware edge rate limiting, secret rotation, log review, privacy/data retention and incident response |
| Frontend / accessibility | Browser medicine search, identity, ADME, safety, dosing, DDI and provenance views | JavaScript syntax check passes; no live cross-browser/device validation recorded | Browser smoke test, keyboard/screen-reader/accessibility checks, mobile layout, auth/session/logout and failure-state testing |

## Profile-level source review

The companion report `SCIENTIFIC_SOURCE_REVIEW_ACETAMINOPHEN_IBUPROFEN_2026-11-15.md` records a limited FDA/DailyMed source review:

- **Paracetamol / acetaminophen:** FDA consumer safety information and one specific 500 mg OTC DailyMed tablet label were reviewed. The label does not establish complete human ADME/ADMET, a universal dose, full mechanism or all special-population recommendations.
- **Ibuprofen:** one specific DailyMed prescription-tablet PK label and a separate consumer-label safety source were reviewed. Label-specific half-life/Tmax and warnings must not be generalized across all formulations, strengths, indications or jurisdictions.
- These source reviews do not prove the stored profile already contains every reviewed fact and are not independent pharmacist/clinician sign-off.

## Mandatory release gates

1. **Identity gate:** every profile resolves to the correct ingredient/product, including combination components and exact formulation.
2. **Claim gate:** every displayed scientific/clinical claim has a source, source identifier, scope, date and evidence type.
3. **Context gate:** no numeric comparison across incompatible species, population, route, formulation, dose or study conditions.
4. **Unknown-state gate:** missing, empty, failed or ambiguous retrieval is never converted into “safe”, “no risk” or “no interaction”.
5. **Clinical gate:** independent qualified pharmacist/clinician review of each release profile and high-risk workflow, with reviewer, date, scope and sign-off recorded.
6. **Operational gate:** hosted PostgreSQL, HTTPS, authentication, API, browser, monitoring, backups and restore are tested on the actual deployed service.
7. **Regulatory gate:** intended use, user population, jurisdiction, claims and applicable medical-device/software and privacy obligations are reviewed by qualified counsel/regulatory experts before clinical use.

## What may be claimed now

Dhanvantari is a medicine-information and evidence-traceability demonstration with a substantial software foundation and two structurally valid profiles in the latest committed inventory. It is **not** a clinically validated decision-support product, a complete ADMET database, an autonomous dosing tool or a production-certified service.

## What must not be claimed

- “All medicines are scientifically validated.”
- “All clinical domains are complete.”
- “No interaction / no contraindication / safe” solely because no source result was returned.
- “ADMET validated” based only on PubChem descriptors or annotations.
- “Clinically approved” or “clinician reviewed” without signed independent review evidence.
- “Production ready” based only on CI or a successful first deployment.
