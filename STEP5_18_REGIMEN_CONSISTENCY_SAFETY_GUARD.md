# Step 5.18 — Clinical Regimen Consistency, Contraindication & Safety Guard Intelligence

## Scope
Adds a conservative assessment layer for supplied medication regimens and explicit structured safety evidence. The new `engine/clinical_regimen_safety_guard.py` detects duplicate active ingredients, surfaces active label evidence categorized as contraindication/warning/dose limit/frequency limit/route restriction, and forwards explicit DDI evidence/recommendations for review. Evidence is matched only by normalized active-ingredient name; historical/uncertain records are not treated as active findings.

## API
`POST /api/regimen/safety-assess`

Request keys: `regimen` (required, 1–30 entries), optional `safety_evidence` (up to 500 structured records), optional `ddi_assessment`. No patient identifiers or arbitrary request keys are accepted. Results are not persisted.

## Interpretation and limitations
A clean result means only that no conflict was detected in the supplied structured records. It does not establish safety. This milestone does not infer interactions, diagnoses, allergies, contraindications from free text, dose correctness, or patient-specific risk; it does not prescribe, calculate, or modify doses. Clinical review remains required. No external evidence is fetched by this endpoint.
