# Dhanvantari Backend Batch 2 — Layers 4–6

Date: 2026-11-12

## Scope delivered

### Layer 4 — External source integration observability
- Added `engine/source_integration.py` with a source registry for RxNorm, PubChem, PubChem PUG-View, ChEMBL, RxClass, WHO ATC/DDD, openFDA, DailyMed and the bundled experimental LogD dataset.
- Captures provider role, base endpoint, upstream dependencies and interpretation limits.
- Adds conservative source-outcome aggregation. Unknown status strings are normalized to `unknown`; `no_evidence`, `not_found`, `ambiguous`, and `error` remain distinct.
- Does not claim that configured sources are currently reachable or that successful retrieval proves clinical validity.

### Layer 5 — Aggregation and intelligence integration
- Aggregator finalization now attaches `evidence.source_integration` using the observed `evidence.sources` list.
- Reports retrieval counts while preserving `evidence.confidence = not_assigned`.
- Explicitly warns that openFDA and DailyMed may share label lineage and should not automatically be treated as independent corroboration.

### Layer 6 — API integration
- Added `GET /api/sources/registry` for machine-readable source metadata.
- Response explicitly states `live_availability_checked: false`; this endpoint documents source configuration and does not perform network checks.
- Added endpoint and aggregation regression tests.

## Verification

- Pytest: 713 passed, 26 subtests passed.
- Unittest discovery: 704 tests OK.
- Network/live-provider verification was not established in this environment. Prior DNS resolution failures for DailyMed and other external hosts remain a release-validation dependency.

## Limitations / next checks

- The source registry is metadata, not a live health monitor.
- Actual current source availability, credentials (where applicable), rate limits, source-specific response drift, and live profile correctness require environment-level integration tests.
- Full production API authentication/authorization and load testing belong to the later backend hardening batch.
