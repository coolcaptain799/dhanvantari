# Dhanvantari Batch 1 — Layer 4 PK/PD verification

## Verification baseline
User-uploaded archive: `Dhanvantari_Canonical_Working(20261112-153503).zip`

The uploaded project was extracted without its bundled virtual environment, bytecode, or pytest cache. The Layer 4 patch was then applied to that exact snapshot.

## Before Layer 4 — uploaded snapshot
- `python -m pytest -q`: **756 passed, 66 subtests passed**
- `python -m unittest discover -q`: **747 tests, OK**

## After Layer 4 — same snapshot plus Layer 4
- `python -m pytest -q`: **761 passed, 66 subtests passed**
- `python -m unittest discover -q`: **752 tests, OK**
- Net change: **+5 tests in each runner**, with no lost tests indicated by the totals.
- The Layer 4 test module is present and discovered.

## Resolution of the earlier discrepancy
The earlier assistant-side comparison (756/747 versus 755/746) was not reproduced when the patch was applied to the user's newly uploaded project snapshot. On the user's uploaded snapshot, both test runners increase by exactly five. The earlier one-test decrease was therefore a working-copy/baseline mismatch, not a regression demonstrated in this current snapshot.

## Layer 4 implementation
- Conservatively extracts explicitly labelled DailyMed PK observations: Cmax, Tmax, AUC, half-life, clearance, and volume of distribution.
- Requires an explicit parameter label and recognised unit.
- Preserves source sentence, value string, unit, source, and evidence/extraction classification.
- Keeps raw label-derived observations separate from the frozen ADME schema.
- Aggregates observations at `pharmacology.pharmacokinetics.quantitative_parameters`.
- Adds focused tests for explicit extraction, provenance, false-positive rejection, deduplication, and no-source behavior.

## Scientific limitations
- Values remain source strings; no unit conversion or cross-study harmonisation is performed.
- Route, formulation, dose, analyte, population, and study design require explicit context before comparison or clinical interpretation.
- No live DailyMed provider verification is claimed. The unittest run attempted a live DailyMed request, but DNS resolution failed in this environment.
- Existing PD target/mechanism logic is retained; the new quantitative extraction focuses on PK parameters.
- Passing tests establish local regression behavior, not clinical validation or complete PK/PD coverage.
