# Step 5.17 — Clinical Dose Rule Validation & Calculation Intelligence

## Scope

Adds a strict structured-rule validation layer and a transparent arithmetic preview endpoint. It does not parse narrative label text into executable rules and does not recommend or prescribe a regimen.

## Rule requirements

A rule must provide unique evidence identifiers, explicit source verification, explicit clinician approval, indication, route, dosage form, calculation basis, dose value/unit, frequency, and single/daily maxima. Supported arithmetic bases are fixed mg, mg/kg, and mg/m². Only mg is supported; no unit conversion is inferred.

## Validation gates

- Strict allow-lists reject unknown fields and patient identifiers.
- Non-finite values, booleans masquerading as numbers, invalid bounds, and inconsistent maxima are rejected.
- Patient indication, route, dosage form, age, and any rule-defined weight bounds must match.
- Optional renal and hepatic scope allow-lists must explicitly cover the supplied status.
- Missing required weight or body-surface-area inputs block calculation.
- Exceeding a maximum blocks the calculation; values are never silently capped.

## API

- `POST /api/dosing/rule/validate` — body contains exactly `dose_rule`.
- `POST /api/dosing/calculate-preview` — body contains exactly `dose_rule` and `patient_inputs`.

Both endpoints are on-demand, do not persist data, and return a rule fingerprint plus evidence IDs. The calculation response is explicitly `calculation_preview_only` and requires independent clinician review.

## Non-goals and safeguards

- No automatic extraction of executable rules from label prose.
- No renal/hepatic adjustment inference; a supplied rule must explicitly cover the supplied status.
- No automatic dose capping; exceeding a maximum blocks processing.
- No product-strength-to-tablet or concentration-to-volume conversion.
- No individualized prescription or treatment recommendation.
- Schema validation does not establish clinical correctness of a rule.
- The local development server has no authentication; use synthetic/de-identified data only.
