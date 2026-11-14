# Step 5.13 — Multi-Source Clinical Evidence Reconciliation

## Delivered scope

- Added `engine/clinical_ddi_evidence_reconciliation.py` and exposed its additive
  result as `clinical_evidence_reconciliation` on `/api/ddi/identity-check`.
- Applies the existing pair identity eligibility gate. Ineligible, conflicting,
  or unassessed pairs do not proceed to reconciliation.
- Collects pair-specific DailyMed structured clinical PK evidence and validated
  openFDA avoid-use, dose-adjustment, and monitoring recommendations. General
  CYP context and un-attributed label mentions are not promoted to pair evidence.
- Preserves source family, stable source locator, label version, effective date,
  section, dose/route/formulation/population scope, and the original source record.
- Groups exact normalized statement repeats without deleting records or treating
  repeated text as independent confirmation.
- Flags explicit avoid-use versus explicit permissive/no-adjustment statements as
  unresolved disagreements. Monitoring or dose-adjustment statements alone are
  not automatically interpreted as contradictions.
- Produces a chronology of source records with parseable effective dates.

## Interpretation limits

This is a conservative reconciliation and audit layer, not a clinical adjudicator.
It does not select a controlling label, assign source authority weights, infer a
patient-specific recommendation, calculate DDI probability/severity, or conclude
that absence of evidence means safe coadministration. Similar statements across
source families may derive from the same underlying label and are not necessarily
independent evidence. Scope differences are preserved for review rather than
resolved by heuristic assumptions.

## API compatibility

The new `clinical_evidence_reconciliation` object is additive. Existing response
fields remain present and unchanged by this milestone.
