# Step 5.22 — Medication Evidence & Clinical Data Quality Intelligence

Adds metadata-level quality review for supplied medication evidence: missing links, unresolved evidence references, incomplete source/scope metadata, withdrawn or superseded status markers, and unlinked records. It does not authenticate sources or judge clinical truth.

API: `POST /api/medications/evidence-quality` with `medications`, `evidence_records`, optional `as_of_date`.
