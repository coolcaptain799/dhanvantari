# Dhanvantari Step 5.8A — DailyMed Evidence Attribution

## Purpose
Adds conservative classification of the DailyMed records already retrieved for each identity-eligible partner. It distinguishes partner-specific CYP mechanism evidence, explicit partner mentions in label sections, class-level guidance, general CYP pathway information, and non-pair-specific label evidence.

## Files
- `engine/clinical_ddi_evidence_attribution.py` (new)
- `engine/clinical_ddi_pair_retrieval.py` (updated)
- `test_clinical_ddi_evidence_attribution.py` (new)

## Apply
Copy the two files under `engine` into the matching project `engine` directory. Copy the test to the project root (or your existing test directory).

## Verify
```powershell
py -m py_compile engine/clinical_ddi_evidence_attribution.py engine/clinical_ddi_pair_retrieval.py
py -m unittest test_clinical_ddi_evidence_attribution -v
py -m unittest test_clinical_ddi_pair_retrieval -v
```

## Interpretation guardrails
- Exact normalized medicine-name matching is used; substring fragments are not accepted.
- CYP inhibitor/inducer matches are labelled as mechanism evidence, not confirmed clinical DDIs.
- General DDI section text and class-level guidance remain contextual evidence.
- `pairwise_conclusion` remains `not_established`; no severity or risk score is produced.
- The classifier preserves source identifiers present in each evidence record. Existing DailyMed extraction metadata is carried through when available.
