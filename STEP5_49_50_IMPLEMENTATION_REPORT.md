# Dhanvantari Steps 5.49–5.50 implementation report

## Step 5.49 — scientific evidence/retrieval status semantics

Updated `engine/aggregator.py` so pharmacodynamics evidence status and retrieval completeness are represented separately. Previously, a ChEMBL retrieval error combined with a successful DailyMed response containing no PD narrative could be mislabeled `no_evidence`. The updated logic reports `retrieval_incomplete` when evidence is absent and at least one assessment source failed; preserves `available` when one source supplies evidence while another fails; and reports `no_evidence` only when both configured assessment sources complete successfully without evidence.

Added `engine/test_pd_retrieval_status_semantics.py` with four regression tests covering those cases.

## Step 5.50 — PostgreSQL migration groundwork

Added a PostgreSQL JSONB schema migration and optional psycopg dependency declaration. This is groundwork only. The current runtime repository remains SQLite-specific; no PostgreSQL runtime adapter or live PostgreSQL connection test is included. Do not configure the deployed app with a PostgreSQL URL yet. Production persistence remains incomplete until the adapter, migrations runner, import path, and provider-backed integration tests are delivered.

## Verification

- Focused source-status regression set: 13 passed.
- Broad suite excluding two path/fixture-dependent modules: 787 passed, 66 subtests passed.
- `compileall` for engine, database and webapp: passed.
- Full unfiltered suite: 788 passed, 66 subtests passed, 2 failed, 4 errors. The failures/errors arise in existing tests that assume the checkout directory is named `Dhanvantari_Canonical_Working`, require bundled profile fixtures that are deliberately excluded from the clean package, or expect catalog profile coverage from those bundled files. They are not reported as passing.

## Remaining work

- Implement a PostgreSQL repository adapter and migration runner.
- Add live PostgreSQL integration tests and SQLite-to-PostgreSQL import validation.
- Validate universal search end-to-end against diverse ingredient/product/combination queries and external sources.
