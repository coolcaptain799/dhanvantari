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
