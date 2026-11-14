# Dhanvantari Canonical Working Package — Audit Manifest

Audit date: 2026-11-12

## Source selection

Selected source: user-uploaded `Dhanvantari_Canonical_Working(6).zip`.
Development milestone baseline: Step 5.30.

## Packaging

- Existing application source and tests retained.
- Audit corrections and regression tests are documented in `BACKEND_AUDIT_2026-11-12.md`.
- Virtual environments, Python bytecode, and test caches are excluded from the refreshed canonical archive.
- SQLite database file and project data assets are retained.

## Verification on the refreshed source tree

- `python -m pytest -q`: 707 passed, 26 subtests passed.
- `python -m unittest discover -v`: 698 tests passed.
- `python tools/verify_safety.py`: 27/27 passed.
- `python tools/verify_dependencies.py`: 9/9 installed; all exact pins present.
- `python -m compileall -q APIs database engine webapp main.py`: passed.
- Acetaminophen sample profile: valid UTF-16 JSON; 31 stringified `ADMEEvidence` representations converted into structured objects and covered by regression checks.

## Limitations

- Live external API smoke test was attempted but failed because DNS resolution was unavailable in the execution environment. Live source reliability is therefore unverified.
- Automated tests and extraction checks do not establish clinical correctness or independent clinical validation.
- The local HTTP server has no authentication. Remote binding is disabled by default, but this is not production-grade security.
- Persistence is SQLite. PostgreSQL integration is not implemented in this snapshot.
- Full catalog-wide profile validation, database migration/backup/recovery, security controls, load testing and production deployment remain open.
