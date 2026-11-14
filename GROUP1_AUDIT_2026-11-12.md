# Dhanvantari Group 1 Audit — Layers 1–3

Date: 2026-11-12

## Scope

- Layer 1: medicine identity and profile inventory
- Layer 2: profile/database identity consistency
- Layer 3: scientific evidence structure and provenance boundaries

## Changes in this audit patch

1. PubChem dataset inventory now extracts and reports PubChem CID, source RecordTitle, filename identity, and a conservative source-identity consistency check.
2. PubChem dataset inventory now distinguishes medicines with a structured profile from dataset-only medicines; PubChem datasets are not treated as complete clinical profiles.
3. SQLite profile auditing now checks normalized_name against canonical_name and compares ingredient/product RxNorm columns with the embedded profile identity. A populated PubChem CID column is checked against an embedded PubChem CID when one is available.
4. Added regression tests for source identity matching, dataset/profile coverage, and database identity-column mismatch detection.

## Current inventory result

- Structured medicine profiles inspected: 2
- Structurally valid profiles: 2
- Structurally invalid profiles: 0
- PubChem ADME datasets inventoried: 10
- PubChem dataset identities consistent with source RecordTitle: 10/10
- Medicines with structured profiles: acetaminophen, ibuprofen
- Dataset-only medicines requiring profile assembly/validation: amlodipine, amoxicillin, aspirin, atorvastatin, azithromycin, diclofenac, metformin, omeprazole
- Duplicate type-scoped RxNorm IDs: 0
- Catalog audit source errors: 0

## Verification after patch

- Focused Group 1 tests: 12 passed, 40 subtests passed
- Full pytest suite: 733 passed, 66 subtests passed
- Full unittest discovery: 724 tests passed
- Python compileall: passed
- Safety verification: 27/27 checks passed

## External-source limitation

The safety verification's separate live DailyMed history request could not resolve `dailymed.nlm.nih.gov` in this execution environment. This is recorded as an environment/network limitation; it is not counted as a successful live API check. The 27/27 result refers to the local extraction and mapping checks printed by the safety verifier.

## Clinical validation boundary

This audit validates structural identity consistency, extraction plumbing, and evidence provenance. It does not establish the clinical correctness or completeness of ADME/ADMET, pharmacokinetics, pharmacodynamics, toxicity, contraindications, interactions, or special-population recommendations. Missing values remain unknown/unassessed, not negative or safe. Eight dataset-only medicines still require validated profile assembly before they can be represented as complete clinical profiles.
