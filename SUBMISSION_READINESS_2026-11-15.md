# Dhanvantari submission-readiness checkpoint — 2026-11-15

## Executive status

The current `main` branch includes merged PR #9 (catalog inventory count correction), PR #10 (clinical safety retrieval completeness correction), and PR #11 (submission-readiness documentation). The post-merge GitHub Actions run #43686051479 on commit `398fc2ebac399b0b07d73aeb9e995b13c1723baa` completed successfully.

This checkpoint is a repository-based audit. It is not a live hosted-site test, independent scientific review, pharmacist sign-off, or production certification.

## Catalog inventory findings

The committed catalog inventory currently identifies:

- **2 structurally valid medicine profiles:** acetaminophen and ibuprofen.
- **0 structurally invalid profiles** in the inventory snapshot.
- **10 separate PubChem ADME dataset files.**
- Of those 10 datasets, **2 match an existing profile by conservative normalized filename identity** and **8 are dataset-only** (amlodipine, amoxicillin, aspirin, atorvastatin, azithromycin, diclofenac, metformin and omeprazole).
- No duplicate type-scoped RxNorm identifiers or source errors were recorded in that inventory snapshot.

A PubChem ADME dataset is not a complete medicine profile. Dataset-only records must not be advertised as fully supported or clinically validated medicines.

## Scientific and clinical coverage caveats

Both inventoried profiles report ADMET as `not_assessed`. Both also have the following special-population domains unassessed: pregnancy, lactation, pediatric, geriatric, renal and hepatic.

Structural schema validity confirms that the profile has the required shape. It does not verify that every scientific value is correct, current, clinically applicable, or independently reviewed.

The clinical safety retrieval correction now distinguishes:
- available evidence with complete source retrieval;
- partially available evidence when at least one source failed;
- retrieval incomplete when no safety records were found and a configured source failed;
- not assessed / not found only within the actual retrieval scope.

No missing section or absent evidence should be interpreted as proof of safety.

## Submission-safe product description

Dhanvantari is a medicine information and evidence-traceability platform that aggregates structured medicine identity, scientific and regulatory-label information from configured sources. It exposes source/retrieval limitations and distinguishes missing evidence from negative findings. Its current repository snapshot contains two inventoried medicine profiles and ten separately inventoried PubChem ADME datasets.

## Release checklist

| Check | Current evidence | Status |
|---|---|---|
| Main branch regression | Post-merge CI run #43686051479 on `398fc2eb` successful | Passed |
| PubChem inventory counting | Actual `Record` entries counted; regression tests added | Passed in PR CI |
| Partial label retrieval semantics | Partial source failures are surfaced explicitly; regression tests added | Passed in PR CI |
| Complete profile catalogue | 2 profiles inventoried; 8 dataset-only entries are not complete profiles | Limited |
| ADMET completeness | Not assessed in both inventoried profiles | Gap |
| Special-population evidence | Six domains unassessed in both profiles | Gap |
| Independent clinical review | No sign-off artifact found in this checkpoint | Not established |
| Live provider reliability | Prior audit recorded live retrieval/DNS limitations; current CI uses controlled test conditions | Not established |
| Hosted deployment / production operations | Hosted DB, backup/restore, monitoring, edge rate limiting and load checks remain unverified | Not established |

## Immediate submission guidance

For a demonstration, show the working search/profile workflow and clearly disclose evidence coverage and retrieval status. Do not label the platform or all profiles as clinically validated. Do not expose patient-specific prescribing or dosing previews as recommendations. Use synthetic/de-identified data in demonstrations.

## Scope and reproducibility

This checkpoint is based on the repository inventory artifacts `medicine_catalog_audit.json`, `reports/medicine_catalog_audit.json`, the profile schema, the clinical safety assembler, and the latest successful post-merge GitHub Actions run. It records repository state as inspected on 2026-11-15; rerun `python tools/audit_medicine_catalog.py` against the intended release database to refresh counts before packaging.


## Follow-up scientific-context correction — 2026-11-15

After this checkpoint was first prepared, PR #14 and PR #16 were merged into `main`.

- PR #14 made species and age-group population context inference independent, so explicit species context does not suppress age-group extraction and vice versa.
- PR #16 made text-based inference conservative: a source text mentioning both animal and human subjects does not get forced into one species; text mentioning both paediatric and adult populations does not get forced into one age group.
- Regression coverage was added for both mixed-context cases. PR #16 CI run #43692168416 (run #135) passed before merge.
- These changes reduce false context assignments during ADME comparisons. They do not verify the underlying ADME values or replace source-level scientific review.
- A fresh post-merge main-branch CI run is required and should be recorded before final release packaging.


## Initial source-grounded reference-medicine review — 2026-11-15

A first external source review has been added at [reports/SCIENTIFIC_SOURCE_REVIEW_ACETAMINOPHEN_IBUPROFEN_2026-11-15.md](reports/SCIENTIFIC_SOURCE_REVIEW_ACETAMINOPHEN_IBUPROFEN_2026-11-15.md).

- Acetaminophen: FDA safety guidance and a specific 500 mg DailyMed OTC label were reviewed. Product-specific label facts are not generalized to every formulation or jurisdiction.
- Ibuprofen: DailyMed prescription-tablet PK information and a separate product label's cardiovascular, GI, renal and pregnancy warnings were reviewed.
- The review explicitly records which scientific claims remain unestablished and the metadata needed before numeric evidence can be compared.
- This is a source-location and claim-scope review, not a completed profile correction, comprehensive literature review or independent clinical sign-off. Existing profile ADMET and special-population gaps remain open.
