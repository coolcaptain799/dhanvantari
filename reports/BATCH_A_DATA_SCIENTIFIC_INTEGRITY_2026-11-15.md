# Batch A — Data and scientific integrity hardening

Date: 2026-11-15  
Base: `main` at `acf730495b43aed214506587203850b4fa02452d`

## Scope

This batch adds a conservative, read-only scientific-integrity audit utility and regression tests. It is additive: it does not rewrite existing medicine profiles, infer missing values, change clinical recommendations, or modify live API response contracts.

## Three workstreams

1. **Profile completeness:** validates core identity and required domain containers; reports missing RxNorm identifiers as warnings; explicitly reports ADMET and six special-population coverage gaps.
2. **Evidence traceability:** checks claim records for a value, source, evidence type and a traceable reference such as a DailyMed set ID, PubMed identifier, DOI, source URL, section or study identifier.
3. **Scientific context:** for numeric PK/PD/ADMET claims, reports missing population/species, route, formulation and dose/study context. It does not compare incompatible values or assign clinical truth.

## New files

- `engine/scientific_integrity.py` — pure, non-mutating audit functions.
- `test_scientific_integrity.py` — regression tests for missingness, provenance, numeric context, structural errors and conservative release boundaries.

## Run

```powershell
python -m unittest test_scientific_integrity -v
python -m unittest discover -v
```

## Interpretation

A profile can be structurally valid while having major scientific coverage gaps. A traceable claim is not automatically a true or clinically applicable claim. A metadata warning does not delete the source observation. Missing, empty, failed or ambiguous retrieval must remain unknown and must never become “safe”, “no interaction” or “no risk”.

## Current repository baseline

The latest inventory committed before this batch records two structurally valid profiles (acetaminophen, displayed canonically as paracetamol, and ibuprofen) and ten separate PubChem ADME dataset files. Both profiles have ADMET and all six special-population domains unassessed. Those dataset files are not ten additional complete profiles.

## Not claimed

This batch does not constitute independent pharmacist/clinician validation, comprehensive scientific fact-checking, a complete ADMET assessment, or production certification. Existing profile data are not silently upgraded to assessed status.

## Local catalogue audit command

The new read-only CLI audits profile-named JSON files and the local SQLite `medicine_profiles` table, then writes a machine-readable report:

```powershell
python tools\\validate_scientific_integrity.py
```

Optional explicit files:

```powershell
python tools\\validate_scientific_integrity.py --profile acetaminophen_live_profile.json
```

The default output is `reports/scientific_integrity_audit.json`. Structural failures and unreadable sources return a non-zero exit code; scientific coverage gaps remain reportable findings rather than fabricated pass/fail clinical conclusions.
