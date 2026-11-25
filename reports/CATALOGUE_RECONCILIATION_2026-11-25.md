# Catalogue reconciliation — 2026-11-25

## Verified source and run

- Repository: `coolcaptain799/Dhanvantari`
- Branch: `main`
- Audited commit: `603c3dd3e6cb5f1801cf894429a5b3d5ae9ee12b`
- GitHub Actions run: `45667507954` — completed successfully.
- The audit artifact was downloaded and inspected directly from the run.

## Current committed-checkout inventory

| Measure | Result |
|---|---:|
| Profile-named JSON records | 1 |
| Structurally valid profile records | 1 |
| Structurally invalid profile records | 0 |
| PubChem ADME dataset files | 10 |
| Dataset-only medicines | 9 |
| Duplicate type-scoped RxNorm IDs | 0 |
| Source errors | 0 |
| Database profile rows visible to CI audit | 0 |

The one committed profile is `acetaminophen_live_profile.json` (active ingredient, RxNorm 161). It is structurally valid, but the audit reports ADMET as `not_assessed`, all six configured special-population domains as unassessed, 104 evidence records, and 25 traceable evidence records. Structural validity is not scientific or clinical validation.

The ten dataset files are:
- Acetaminophen (CID 1983)
- Amlodipine (CID 2162)
- Amoxicillin (CID 33613)
- Aspirin (CID 2244)
- Atorvastatin (CID 60823)
- Azithromycin (CID 447043)
- Diclofenac (CID 3033)
- Ibuprofen (CID 3672)
- Metformin (CID 4091)
- Omeprazole (CID 4594)

Nine datasets have no matching committed profile JSON. Their presence is source material only, not a completed medicine profile.

## Why an older report showed two profiles

The historical `reports/medicine_catalog_audit.json` records two profiles: the committed acetaminophen JSON and an ibuprofen record read from a developer-local SQLite database row (`database:5c07e1dc-37d8-4e87-84ea-c94109ad2e93`, RxNorm 5640).

That historical report also contains a Windows-local database path. The SQLite database itself is not present as a tracked file in the GitHub repository. A clean GitHub Actions checkout therefore cannot reproduce that developer-local row. The fresh CI audit correctly sees one committed JSON profile and zero database rows. This is a reproducibility / source-control gap, not evidence that the historical report was fabricated.

## Immediate engineering conclusion

The ibuprofen profile is not currently recoverable as a complete profile from the tracked GitHub files. The repository has:
- a PubChem ADME dataset for ibuprofen (CID 3672);
- an older inventory summary showing that an ibuprofen profile once existed in a local SQLite database, with RxNorm 5640;
- a source-review document with selected DailyMed label findings.

It does **not** contain the full historical ibuprofen profile JSON or the local database row payload. Therefore we must not manufacture a supposedly complete ibuprofen profile by copying acetaminophen fields, treating PubChem annotations as full ADMET, or filling unknown clinical domains.

## Next controlled remediation

1. Reconstruct a version-controlled *partial* ibuprofen ingredient profile from the v2.0 schema and traceable sources, explicitly retaining unknown/unassessed fields and the correct ingredient identity (RxNorm 5640; PubChem CID 3672).
2. Preserve every source claim's scope: label set ID, jurisdiction, formulation, strength, route, population and date. Keep PubChem source annotations separate from clinical-label evidence.
3. Add audit tests that prove the new profile is discovered, maps to the ibuprofen dataset, and remains `partial_profile` rather than `complete_profile`.
4. Re-run the complete GitHub CI workflow and inspect the resulting artifact.

No claims of complete scientific coverage, validated ADMET, independent clinical review, or production readiness are made by this reconciliation.
