# Step 5.15 — Patient Context Intelligence

## Goal

Add a conservative, on-demand layer that matches a supplied patient context to safety statements already present in a medicine profile. This is an evidence-retrieval and organization feature, not a diagnostic, dosing, or patient-risk prediction engine.

## Implementation

- Added `engine/patient_context_intelligence.py`.
- Added `POST /api/patient-context/assess` to `webapp/server.py`.
- Added 76 unit tests in `test_patient_context_intelligence.py`.
- Added 17 HTTP/API integration tests in `test_patient_context_endpoint.py`.
- Kept the existing `DrugRecord` schema and all existing endpoints unchanged.
- Patient context is processed for the request only and is not added to a `DrugRecord`, database, or profile cache.
- The endpoint accepts an existing `medicine_profile` object, so it does not repeat or trigger external medicine-source retrieval.

## Supported context

The request accepts only these context fields:

- `age_years`: numeric value from 0 to 120. Values below 18 surface pediatric label sections; values 65 or older surface geriatric label sections. These are retrieval buckets, not dosing or eligibility rules.
- `pregnancy_status`: `pregnant`, `not_pregnant`, or `unknown`; optional `pregnancy_trimester` 1, 2, or 3 is accepted only when status is `pregnant`.
- `lactation_status`: `breastfeeding`, `not_breastfeeding`, or `unknown`.
- `renal_function`: optional impairment status (`normal`, `mild`, `moderate`, `severe`, `end_stage`, `unknown`), eGFR, creatinine clearance, and assessment date.
- `hepatic_function`: optional impairment status, Child-Pugh class A/B/C, and assessment date.
- `comorbidities`: up to 30 plain-language condition phrases, each no longer than 100 characters.
- Optional `ddi_assessment`: an existing `/api/ddi/identity-check` response. DDI context matching is enabled only when the pair is structurally verified and the reconciliation identity status is `matched`.

Patient identifiers (name, date of birth, patient ID, MRN, email, phone, address, and similar identifiers) are not accepted. Unknown fields are rejected.

## API contract

`POST /api/patient-context/assess`

The client first obtains a medicine profile from the existing medicine endpoint, then sends that profile with the context:

```json
{
  "medicine_profile": {
    "identity": {"generic_name": "example-drug"},
    "safety": {
      "clinical_safety_intelligence": {
        "records": [
          {
            "domain": "renal",
            "source": "DailyMed",
            "section": "Renal Impairment",
            "text": "Source label wording is preserved.",
            "provenance": {"label_set_id": "example-spl-set"},
            "scope": {"route": "ORAL"}
          }
        ]
      }
    }
  },
  "patient_context": {
    "age_years": 72,
    "renal_function": {
      "impairment_status": "moderate",
      "egfr_ml_min_1_73m2": 42
    },
    "comorbidities": ["heart failure"]
  },
  "ddi_assessment": {
    "structural_identity_verified": true,
    "clinical_evidence_reconciliation": {
      "identity_status": "matched",
      "records": []
    }
  }
}
```

The real request should pass the `record` object from the existing `/api/medicine` endpoint response. The abbreviated profile above only illustrates the relevant fields.

Response fields include:

- `status` and `assessment_type`
- `persistence: not_persisted`
- `patient_context_intelligence.context_summary`
- `domain_assessments`
- `matched_evidence` with source, original wording, provenance, product scope, match type, and matched context factors
- `unmatched_context_factors`
- optional `ddi_context_assessment`, which only matches population/condition language from an explicitly structurally verified drug pair
- explicit interpretation policy and limitations

## Matching behavior

- Pediatric, geriatric, pregnancy, lactation, renal, and hepatic contexts surface corresponding label domains.
- Pregnancy/lactation combined and general special-population label sections can be surfaced for the applicable context.
- Renal and hepatic measurements are not converted into disease stages, dose recommendations, or dosing schedules.
- Comorbidity phrases are compared against source text using normalized phrase-boundary matching. These are labeled `lexical_candidate`; the engine does not claim a validated clinical association.
- Optional DDI context matching uses pair-specific records from the DDI reconciliation response only when `structural_identity_verified` is true and reconciliation identity is `matched`. Explicit population/condition wording is surfaced as a candidate; it does not establish an individualized interaction risk.
- The same source statement matched by multiple context factors is returned once with all matching factors.
- Evidence from different sources or different label versions remains distinct.
- Legacy `special_populations` fields may be surfaced, but are explicitly marked as lacking attached provenance.

## Interpretation and safety boundaries

- No diagnosis, severity score, risk probability, dose, or regimen is generated.
- No matching evidence is not evidence of safety.
- Original label wording and available provenance are retained.
- Product route, formulation, strength, indication, label version, and source scope must be checked before clinical application.
- The endpoint does not persist context. The current local development server has no authentication and is not approved for real patient data or production use. Use synthetic/de-identified test context only until authentication, transport security, access control, audit, retention, and privacy controls are independently implemented and reviewed.

## Verification

Development-environment results after Step 5.15:

- New connected patient-context unit and API tests: 93 passed.
- Full pytest suite: 566 passed, 26 subtests passed.
- `unittest discover`: 557 passed.
- Python compilation: passed.
- Canonical and patch ZIP integrity: passed.

Live external-source connectivity was not needed for this milestone because the context engine consumes an existing profile and uses deterministic local fixtures. This does not establish correctness of the upstream label content or clinical validity of any match.
