# Dhanvantari Batch 1 — Layer 3 ADME/ADMET checkpoint

Baseline: `Dhanvantari_Canonical_Working(10).zip` plus the already integrated Layer 1 and Layer 2 changes.

## Implemented in this checkpoint

- Added `extract_pubchem_toxicology_annotations()` to `engine/pubchem.py`.
- Recursively extracts PubChem PUG-View toxicology-related annotations from nested sections.
- Retains original text, section path, PubChem reference numbers and resolved reference records.
- Labels source evidence type as `unknown` unless independently established; marks interpretation as `source_text_only`.
- Connected the extracted result to `record.safety["pubchem_toxicology_evidence"]` in `engine/aggregator.py`.
- Does not infer safety from missing annotations, assign hazard classifications, or turn text into clinical risk conclusions.
- Added six focused regression tests in `engine/test_pubchem_toxicology_annotations.py`.

## Layer 1 and Layer 2 preservation

The consolidated patch also includes the already integrated Layer 1 and Layer 2 source changes relative to ZIP (10), including molecular structure retrieval/metadata and physicochemical/thermodynamic evidence handling, plus their two focused test files.

## Validation executed in the working copy

- Focused Layer 3 tests: 6 passed.
- Full pytest: 756 passed, 66 subtests passed.
- Full unittest: 747 tests passed (`OK`).
- Python compilation: `engine/pubchem.py` and `engine/aggregator.py` passed.
- Archive integrity: verified after packaging.

## Explicit limitations

- These tests validate local extraction and integration plumbing, not live PubChem availability.
- The extracted PubChem toxicology annotations are source text, not independently adjudicated clinical evidence or a validated toxicological risk score.
- Absence of a PubChem annotation is not evidence of absence of toxicity.
- Full ADMET completeness across the intended medicine catalogue remains unverified. Metabolism, transporters, organ-specific toxicity, species/population context, dose-response and cross-source clinical reconciliation still require further validation.
- The unittest suite attempted a live DailyMed request, which failed DNS resolution in this execution environment; the local unittest suite still completed successfully.
