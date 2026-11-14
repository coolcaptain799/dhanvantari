# Dhanvantari Step 5.8B.1 — API Integration Correction

## Root cause fixed
The pair retrieval layer already collected structured PK evidence and evidence attribution, but `webapp/server.py` omitted both fields from the API response. It also returned `ADMEEvidence` objects inside partner lists, which JSON's `default=str` rendered as opaque strings.

## Patch files
- `webapp/server.py` — returns `clinical_pk_evidence` and `evidence_attribution` in `clinical_ddi_evidence`.
- `engine/clinical_ddi_pair_retrieval.py` — converts `ADMEEvidence` records to dictionaries and annotates exact duplicate statements without deleting source records.
- `tests/test_pair_evidence_serialization.py`
- `tests/test_clinical_ddi_response_payload.py`

## Apply
From the extracted patch folder, copy:
- `engine/clinical_ddi_pair_retrieval.py` to your project's `engine` folder.
- `webapp/server.py` to your project's `webapp` folder.
- Copy the two test files into your project root.

Do not replace `engine/clinical_ddi_retrieval.py` or `engine/dailymed_clinical_ddi_pk.py`; this patch does not change their extraction logic.

## Run (project root, activated .venv)
```powershell
py -m py_compile webapp/server.py engine/clinical_ddi_pair_retrieval.py
py -m unittest test_pair_evidence_serialization -v
py -m unittest test_clinical_ddi_response_payload -v
py -m unittest test_clinical_ddi_pair_retrieval -v
py -m unittest test_clinical_ddi_evidence_attribution -v
py -m unittest test_clinical_ddi_pk_pair_retrieval -v
```

The first two test modules are new for this correction. The final three are regression tests from earlier DDI milestones and should already exist in the working project.

## Scientific limits
- AUC/Cmax findings are exposed only if the structured DailyMed PK extractor actually returns matching rows.
- Exact duplicate statement groups are annotations; every manufacturer's original label record and provenance are retained.
- No pairwise interaction, severity, or clinical risk is inferred from co-mention or a CYP mechanism.
