# Dhanvantari Backend Audit — 2026-11-12

## Source snapshot

- Audited package: `Dhanvantari_Canonical_Working(6).zip`
- Recorded application milestone baseline: Step 5.30
- Archive integrity: passed before extraction
- Working copy excludes the bundled virtual environment, bytecode and pytest cache during audit

## Verified checks after the current changes

- `python -m pytest -q`: 707 passed, 26 subtests passed
- `python -m unittest discover -v`: 698 passed
- `python tools/verify_safety.py`: 27/27 passed
- `python -m compileall -q APIs database engine webapp main.py`: passed
- Profile JSON: valid UTF-16 JSON, schema version 2.0, active ingredient acetaminophen

## Changes made in this audit

1. DailyMed `ADMEEvidence` objects from the standard DDI extraction categories are normalized to dictionaries before being attached to the medicine record.
2. The bundled acetaminophen profile had 31 stringified `ADMEEvidence(...)` values across mechanism and interaction evidence. These were converted to structured JSON objects using literal-only parsing of the existing representations. Evidence values and provenance fields were retained; no new scientific claims were added.
3. The HTTP JSON response serializer no longer uses `default=str`. Unsupported Python objects or non-finite values produce a generic HTTP 500 response instead of being silently converted into strings.
4. Remote HTTP binding is disabled by default. Binding to a non-loopback address requires explicit `DHANVANTARI_ALLOW_REMOTE=1`; this does not add authentication and is not a production security solution.
5. Removed unused `psycopg` and `psycopg-binary` requirements. The inspected persistence implementation is SQLite, not PostgreSQL.
6. Added regression tests for structured evidence serialization, profile integrity, and safe local-only server binding.

## Nine backend workstreams — current audit disposition

| Layer | Audit disposition | Evidence / remaining work |
|---|---|---|
| 1. Live profile validation | Partially addressed | Acetaminophen sample audited and repaired structurally; full medicine-catalog audit remains |
| 2. Data integrity | Partially addressed | Dataclass stringification fixed and strict response serialization added; broader schema validation and catalog-wide duplicate audit remain |
| 3. Scientific evidence validation | Not fully validated | Evidence structure and provenance retained; scientific content still requires source-by-source and expert review |
| 4. External source integration | Not verified live | Live smoke test attempted; DNS resolution failed in this execution environment, so no external source reliability claim is made |
| 5. Aggregation / intelligence integration | Regression-tested, not fully validated | Existing modules pass automated tests; live source-backed end-to-end behavior remains unverified |
| 6. API / workflow validation | Regression-tested, not fully hardened | Existing API tests pass; broader contract, auth and deployment tests remain |
| 7. Database / persistence | SQLite implemented | SQLite repository/schema and persistence tests exist; PostgreSQL is not implemented; migration, backup and recovery procedures remain |
| 8. Security / privacy | Partially hardened | Loopback-only default and strict JSON serialization; authentication, authorization, encryption, rate limiting and production controls remain |
| 9. Performance / deployment | Not validated | Threaded local server and profile cache exist; load tests, profiling, observability and production deployment remain |

## Important limitations

- Automated test success is not clinical validation.
- The current web server documentation identifies it as a local development server without authentication.
- The live API smoke test could not establish source availability because DNS resolution failed in the execution environment.
- The bundled profile's `null` special-population values and `not_assessed` ADMET status remain unknown/unassessed, not negative findings or evidence of safety.
- The complete medicine catalog was not available as a set of generated profiles in this archive; one profile sample cannot certify every medicine.

## Packaging note

The uploaded archive included a project-local `.venv` and caches. The refreshed canonical package should exclude virtual environments, bytecode, and test caches for portability.
