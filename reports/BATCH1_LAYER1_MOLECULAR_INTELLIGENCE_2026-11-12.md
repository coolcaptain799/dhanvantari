# Dhanvantari — Batch 1, Layer 1 checkpoint

Date: 2026-11-12
Baseline: `Dhanvantari_Canonical_Working(10).zip`

## Implemented in this checkpoint

- PubChem PUG REST property request now includes `IUPACName` and maps it to `chemistry.chemical_name`.
- Added validated-CID SDF retrieval with a 3D-first request and a clearly labelled 2D fallback.
- Structure responses preserve source, CID, format, actual dimensionality, URL, content type and fallback status.
- The aggregator promotes SDF structure data only after the existing PubChem identity gate accepts `validated_name_match`.
- Existing verified chemical names are not overwritten.
- DrugRecord chemistry schema now exposes isomeric SMILES and structure retrieval metadata.

## Validation performed in the extracted ZIP (10) working copy

- Focused molecular-structure tests: 6 passed.
- Full pytest: 742 passed, 66 subtests passed.
- Full unittest: 733 tests passed (OK).
- Python compilation: passed for the modified modules.

## Important limits

- The structure retrieval tests use mocked HTTP responses. A live PubChem request was not certified in this run.
- A 2D SDF fallback is explicitly labelled `2d`; it must not be displayed as a 3D conformer.
- The interactive browser-side 3D molecular viewer is not implemented in this checkpoint; it remains a later platform integration task.
- This checkpoint covers Layer 1 molecular data retrieval and backend mapping, not completion of all five Batch 1 layers.
- Existing full-suite output includes a DailyMed DNS resolution failure in this execution environment; local tests passed, but this does not certify live DailyMed availability.

## Files in this patch

- `APIs/pubchem.py`
- `database/drug_record.py`
- `engine/aggregator.py`
- `APIs/test_pubchem_structure_retrieval.py`
- `reports/BATCH1_LAYER1_MOLECULAR_INTELLIGENCE_2026-11-12.md`
