# Scientific-integrity audit report — schema 1.0

## Purpose and boundary

The report is a read-only structural and evidence-metadata audit of local profile JSON files and medicine-profile records loaded from SQLite or PostgreSQL. It does not retrieve external sources, authenticate source documents, establish scientific truth, assess clinical applicability, or determine patient safety.

A populated provenance field means only that a source reference was recorded. It does not prove that the source exists, supports the claim, is current, or applies to the medicine, population, route, formulation, or dose under review.

Missing information is reported as a gap. It must not be interpreted as a negative finding, evidence of absence, or evidence of safety.

## Generate a report

From the repository root:

```powershell
python tools/validate_scientific_integrity.py --output reports/scientific_integrity_audit.json
```

Optional inputs:

- `--root PATH`: project root used for default profile discovery.
- `--profile PATH`: audit a specific profile; repeat the option for multiple profiles.
- `--db PATH_OR_DATABASE_URL`: explicitly select the SQLite path or PostgreSQL URL.
- `--output PATH`: write the JSON report to the specified path.

When no explicit profile paths are supplied, the tool scans profile-named JSON files below the root while excluding common generated/vendor directories. It also loads medicine-profile records through the configured database audit loader.

## Versioning

The top-level `report_schema_version` is currently `"1.0"`. Consumers should check this field before relying on report structure. A future incompatible change must increment the major version; additive compatible fields may increment the minor version according to project release policy.

## Main report fields

| Field | Meaning |
|---|---|
| `profile_count` | Number of profiles audited from JSON and database inputs |
| `structurally_valid_count` / `structurally_invalid_count` | Profiles passing or failing required structural checks |
| `evidence_quality_summary` | Catalogue-wide evidence status and duplicate counts |
| `profiles` | Per-profile findings, evidence records, warnings and coverage gaps |
| `database_inventory` | Database loader inventory and record counts |
| `source_errors` / `source_error_count` | Profile or database input-loading/decoding failures |
| `invalid_evidence_record_count` | Evidence records with missing core metadata or invalid field types |
| `structural_failure_count` | Alias for structurally invalid profile count |
| `evidence_integrity_failure_count` | Alias for invalid evidence record count |
| `scientific_validity_assessed` | Always `false`; the audit does not establish scientific validity |
| `release_boundary` | Restricts interpretation to a medicine-information and evidence-traceability demonstration |

## Evidence-quality summary

The `evidence_quality_summary` contains:

- `evidence_record_count`: all evidence records discovered.
- `status_counts`: counts by mutually exclusive per-record status.
- `traceable_metadata_count`: records with core fields and recorded provenance, and no invalid field types.
- `missing_core_metadata_count`: records missing one or more of `source`, `evidence_type`, or `value`.
- `invalid_field_type_count`: records with invalid core field types or non-JSON/non-finite values.
- `incomplete_provenance_count`: records without a recognized provenance reference.
- `incomplete_scientific_context_count`: numeric PK/PD-like claims missing context indicators.
- `duplicate_evidence_group_count` and `duplicate_evidence_record_count`: exact duplicate groups and records, reported separately from statuses.
- `scientific_validity_assessed`: always `false`.

The evidence statuses are mutually exclusive. Duplicate detection is an overlay: a record can be included in a status count and also be part of a duplicate group. Therefore duplicate counts must not be added to status counts to calculate the total number of evidence records.

`traceable_metadata_count` means metadata and provenance are present under this audit's rules. It is not source authentication or scientific verification.

## Command exit status

The command exits with status `1` when at least one profile is structurally invalid, at least one evidence record has missing core metadata or invalid field types, or any input/database source error occurred. Otherwise it exits with status `0`.

Incomplete provenance, incomplete scientific context, and duplicate evidence remain visible quality findings; they do not independently trigger a non-zero exit status in schema 1.0.

## Safe interpretation

Do not use this report as a clinical validation certificate, treatment recommendation, dosing authority, interaction clearance, ADMET prediction, or release approval. Independent source-to-claim review and pharmacist/clinician assessment remain separate requirements.
