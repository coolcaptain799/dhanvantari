# Step 5.21 — Unified Patient Medication Safety Orchestration

Adds `engine/patient_medication_safety.py` and `POST /api/patient-medication-safety/assess`.
Connects supplied medication reconciliation, the existing regimen safety guard, optional bounded medication timeline, optional de-identified patient-context summary, and explicit supplied safety/DDI evidence. It does not recompute DDI, re-run patient-context matching, prescribe, change medication, or provide safety clearance. All inputs are processed on demand and not persisted. Use synthetic/de-identified records on the unauthenticated local development server.
