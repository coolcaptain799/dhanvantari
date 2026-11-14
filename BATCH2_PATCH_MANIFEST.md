# Batch 2 patch manifest

Apply this patch over the existing `Dhanvantari_Canonical_Working` folder and overwrite matching files.

Files:
- `engine/source_integration.py` — source registry and conservative source-result summary
- `engine/aggregator.py` — attaches source integration report during evidence finalization
- `engine/test_source_integration.py` — source registry/report tests
- `engine/test_aggregator_source_report.py` — aggregation integration test
- `webapp/server.py` — `GET /api/sources/registry`
- `test_web_application.py` — source registry API test
- `BATCH2_LAYERS4_6_REPORT.md` — implementation scope and verification report

No database schema migration is required.
