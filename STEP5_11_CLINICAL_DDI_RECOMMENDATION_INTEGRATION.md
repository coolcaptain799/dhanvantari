# Step 5.11 — Clinical DDI Recommendation Pipeline Integration

## What changed

This patch closes an integration gap discovered in the canonical archive: the existing openFDA recommendation extractors were present as standalone modules but were not invoked by the live `/api/ddi/identity-check` workflow.

A new `engine/clinical_ddi_recommendation_pipeline.py` now:

1. Requires both partner identities to pass `ddi_identity_eligible` before source retrieval.
2. Uses the RxNorm-normalized name when available to query openFDA.
3. Accepts only labels with exactly one `openfda.generic_name` matching the resolved perpetrator identity.
4. Runs the existing avoid-concomitant-use, dose-adjustment and monitoring extractors.
5. Applies the existing pair correlator as a final exact pair/identity gate.
6. Preserves source label identifiers, version, effective date, application number, and label identity.
7. Retains duplicate source records and annotates duplicate groups rather than deleting evidence.
8. Distinguishes source errors, missing validated labels, no extracted recommendation, and recommendations found.
9. Exposes extractor coverage limits in the API response.

The POST `/api/ddi/identity-check` response now includes a separate `clinical_recommendations` object. The existing `clinical_ddi_evidence` payload remains unchanged.

## Important scientific scope limits

- The avoid-concomitant-use extractor currently recognizes the explicit phrase pattern `Avoid concomitant use of A with B`.
- The dose-adjustment extractor currently recognizes the explicit `Dose/Dosage adjustment of B may be necessary` pattern. It does not derive numerical dose schedules.
- The monitoring extractor remains limited to its currently implemented fluconazole plus named drug-class sentence pattern.
- These are phrase-based regulatory-label extractors, not comprehensive NLP coverage of every possible recommendation.
- An empty extraction result is not a statement that a drug pair is safe or has no interaction.
- Recommendations are source-attributed label statements, not individualized prescribing instructions.
- Molecular identity inconclusive remains explicitly disclosed; it is not promoted to structural confirmation.

## Files changed

- Added `engine/clinical_ddi_recommendation_pipeline.py`
- Added `test_clinical_ddi_recommendation_pipeline.py`
- Updated `webapp/server.py`
- Updated `test_ddi_identity_check_endpoint.py`

## Verification

Baseline before patch from the supplied archive:
- `pytest`: 364 passed, 26 subtests passed.

After patch:
- `pytest -q`: 377 passed, 26 subtests passed.
- `unittest discover -v`: 368 tests passed.
- Connected recommendation/API tests: 19 passed.
- A live DailyMed history request attempted by an existing diagnostic test could not resolve the external host in this environment; the test handled the source failure and the overall test suite passed. No live-source availability claim is made by these results.

Run locally from the project root:

```bash
python -m pytest -q
python -m unittest discover -v
```
