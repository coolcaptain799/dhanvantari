# Step 5.19 — Medication Reconciliation Intelligence

Adds `engine/medication_reconciliation.py` and `POST /api/medications/reconcile`.
Validates a de-identified supplied medication list, normalizes supplied ingredient/route/form strings, detects repeated active ingredient strings and active-status/date mismatches, validates ISO dates, and emits a deterministic reconciliation fingerprint. This is lexical matching only: it does not resolve salts, esters, combination products, adherence, or therapeutic equivalence. Nothing is persisted.
