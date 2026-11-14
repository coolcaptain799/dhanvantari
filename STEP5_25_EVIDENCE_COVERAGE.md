# Step 5.25 — Clinical Evidence Coverage & Completeness Intelligence

Adds deterministic coverage accounting for explicitly requested evidence domains. Records are counted as coverage only when current status, source and scope metadata are supplied. Missing domains and stale/incomplete records are surfaced; no clinical sufficiency or safety conclusion is inferred.

API: consumed by `POST /api/clinical-intelligence/assess` as `required_domains` and `evidence_records`.
