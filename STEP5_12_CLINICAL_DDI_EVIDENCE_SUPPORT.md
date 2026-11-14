# Step 5.12 — Clinical DDI Evidence Support and Source Disagreement

## Objective

Expose a transparent assessment of the *support and traceability* of retrieved DDI evidence. This is not a DDI probability, severity score, or patient-specific risk estimate.

## Implementation

Added `engine/clinical_ddi_evidence_confidence.py` and connected it to the existing
`POST /api/ddi/identity-check` response as the additive `evidence_support` field.

The evaluator:

- Applies both-partner DDI identity eligibility and molecular identity status.
- Separates pair-specific records from general CYP mechanisms and generic label context.
- Counts source families and source locators without treating duplicate records as independent evidence.
- Checks provenance completeness using source, a stable source locator, and version/effective-date metadata.
- Detects only explicit avoid-use versus permissive coadministration language and leaves such disagreement unresolved for review.
- Returns a categorical evidence-support grade (`strong`, `moderate`, `limited`, `insufficient`) with rationale and dimension-level explanations.
- Does not convert the grade into an interaction probability or severity assessment.

## Grade interpretation

- `strong`: structurally matched identities, traceable pair-specific clinical PK evidence, and no detected explicit management disagreement.
- `moderate`: structurally matched identities and traceable pair-specific regulatory evidence, without pair-specific clinical PK evidence.
- `limited`: identity remains inconclusive, provenance is incomplete, or explicit management statements disagree.
- `insufficient`: identity is conflicting/ineligible/not assessed, or no pair-specific evidence is present.

These labels describe evidence support only. They must not be interpreted as clinical risk.

## API compatibility

`evidence_support` is additive. Existing `identity_status`, `identity_resolution`,
`clinical_ddi_evidence`, and `clinical_recommendations` response fields are retained.

## Verification

- Connected DDI integration batch: 46 passed.
- Full `pytest -q`: 394 passed, 26 subtests passed.
- `unittest discover -v`: 385 tests passed.
- Python compilation: passed.
- Tests include identity gating, pair specificity, provenance gaps, duplicate source locators, multiple source families, explicit disagreement, non-conflicting statements, and API exposure.

## Remaining validation boundary

The test suite uses deterministic fixtures and mocks for source retrieval. It does not establish that external regulatory sources are currently reachable, that every possible label phrasing is extracted, or that the evidence grade predicts clinical outcomes. Live-source validation and expert review remain separate release requirements.

## Run locally

```bash
python -m pytest -q
python -m unittest discover -v
```
