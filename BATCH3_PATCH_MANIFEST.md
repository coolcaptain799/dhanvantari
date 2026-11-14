# Batch 3 patch manifest — Layers 7–9

Apply this patch over the existing `Dhanvantari_Canonical_Working` folder and overwrite matching files.

Files:
- `database/connection.py` — shared SQLite connection configuration
- `database/health.py` — non-mutating readiness/integrity diagnostics
- `database/maintenance.py` — explicit database backup helper
- `database/profile_repository.py` — uses centralized connection policy
- `database/schema.sql` — additive non-unique composite indexes
- `webapp/server.py` — optional bearer auth, security headers, safe request logging, health readiness and bounded server behavior
- `test_backend_batch3.py` — Batch 3 regression tests
- `BATCH3_LAYERS7_9_REPORT.md` — implementation scope, verification and limitations

No existing profile records are rewritten by these changes. Run `py create_database_schema.py` to apply additive indexes to an existing local SQLite database.
