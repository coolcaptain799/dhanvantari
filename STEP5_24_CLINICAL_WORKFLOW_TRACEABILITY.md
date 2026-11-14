# Step 5.24 — Clinical Workflow & Decision Traceability

Combines medication reconciliation, evidence metadata quality and monitoring follow-up into a deterministic review envelope. It records supplied workflow status and reviewer role without claiming a review occurred; outputs are non-persistent and fingerprinted.

API: `POST /api/clinical-workflow/assess` with `medications`, `evidence_records`, `monitoring_items`, and optional workflow metadata.
