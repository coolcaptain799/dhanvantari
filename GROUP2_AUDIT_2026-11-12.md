# Dhanvantari Group 2 Audit — 2026-11-12

## Scope

Layers 4–6: external source integration, aggregation/intelligence integration, and API/backend workflow validation.

## Change made

`engine/aggregator.py` now records the PubChem PUG-View retrieval outcome in `record.evidence.sources`, in addition to its existing source timing. Previously, PUG-View was present in the source registry and timed during aggregation, but its outcome was omitted from the per-medicine source inventory and therefore from the generated source integration report. The non-unique product-identity early-return path now also marks PubChem PUG-View as `not_applicable`, consistent with the other ingredient-level enrichment sources.

`engine/test_aggregator_source_report.py` now covers PubChem PUG-View as a registered, counted source in the source integration report.

No clinical values or evidence claims were added or modified.

## Verification in the audit working copy

- Focused source, aggregation, and API test selection: 53 passed.
- Full pytest: 733 passed, 66 subtests passed.
- Full unittest discovery: 724 tests, OK.

## Findings / limitations not silently patched

1. **Browser authentication integration remains incomplete for production mode.** `webapp/server.py` can require a bearer token for API routes, but `webapp/static/app.js` does not send an Authorization header. Do not embed a server API secret in browser JavaScript. A proper login/session or trusted reverse-proxy authentication design is required before exposing this UI in production.
2. **Live external-provider verification is inconclusive in this execution environment.** A DailyMed request failed DNS name resolution. This is an environment/network failure and does not establish that DailyMed itself is unavailable. User-side live smoke testing is still required.
3. Retrieval success remains distinct from evidence availability, scientific correctness, and clinical validity.

## Disposition

The identified source-inventory omission is corrected and regression-tested. Group 2 is not fully production-certified while the browser authentication flow and live-provider verification remain unresolved.
