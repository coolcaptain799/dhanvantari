# Step 5.16 — Clinical Dosing & Regimen Evidence Intelligence

## Scope

Step 5.16 adds a provenance-preserving layer for dosage and administration label evidence from DailyMed and openFDA. It is integrated into the medicine profile and the existing patient-context assessment endpoint.

## Evidence domains

- Dosage and administration
- Dosage forms and strengths
- Renal and hepatic dosing statements
- Pediatric and geriatric dosing statements
- Pregnancy and lactation statements relevant to use

Each record preserves source, label identifiers/version/effective date when available, product scope, original text, and conservative extracted text features (dose quantity tokens, route mentions, frequency/duration/max-dose/titration/loading-maintenance language flags).

## Patient-context integration

`POST /api/patient-context/assess` now also returns `clinical_dosing_context`. It uses the existing patient-context validator and surfaces only dosing-label records associated with supplied age, renal/hepatic function, pregnancy, or lactation context.

## Evidence reconciliation

Potentially restrictive and permissive statements within the same context domain are flagged for review. The engine does not automatically choose a winning label or source. Evidence support is a coverage/provenance grade, not a clinical probability or risk score.

## Non-goals and safeguards

- No individualized dose, frequency, duration, or regimen is calculated.
- Numeric dose expressions are retained as source anchors, not interpreted as a dosing schedule.
- No dose adjustment is inferred from eGFR, creatinine clearance, Child-Pugh class, or age.
- Product, indication, route, dosage form, strength, manufacturer, label version, and jurisdiction must be verified before clinical application.
- Missing evidence is not evidence of safety or a zero dose.
- Patient context remains on-demand and is not persisted by this endpoint.
- The local development server has no authentication; use synthetic/de-identified context only.

## API response addition

The existing patient-context response includes `clinical_dosing_context` with requested domains, matching evidence, provenance/conflict metadata, and `regimen_status: not_calculated`.
