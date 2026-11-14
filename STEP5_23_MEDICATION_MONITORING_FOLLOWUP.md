# Step 5.23 — Medication Monitoring & Follow-up Intelligence

Adds a date-aware tracker for explicitly supplied monitoring instructions, evidence IDs, source metadata, due dates and completion status. It never invents laboratory tests, monitoring intervals or follow-up dates.

API: `POST /api/medications/monitoring` with `monitoring_items`, optional `as_of_date` and `medication_ids`.
