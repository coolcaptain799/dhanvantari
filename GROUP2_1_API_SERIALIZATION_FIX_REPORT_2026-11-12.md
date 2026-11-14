# Dhanvantari Group 2.1 — API serialization blocker fix

Date: 2026-11-12
Baseline: user-uploaded `Dhanvantari_Canonical_Working(20261112-163819).zip`

## Observed user-side failure
The medicine search UI displayed "The server could not serialize its response safely." The server log identified:
`Object of type ADMEEvidence is not JSON serializable`
The failing endpoint was `GET /api/medicine` with HTTP 500. This prevented the browser from receiving the medicine profile, so 3D rendering could not yet be tested.

## Root cause
The aggregator returned typed `ADMEEvidence` dataclass instances nested inside the medicine record. The API serializer intentionally rejected arbitrary Python objects, but the response boundary did not normalize this known evidence dataclass into its declared structured fields.

## Fix
- Added a recursive strict JSON-normalization helper in `webapp/server.py`.
- Dataclasses (including `ADMEEvidence`) are converted by their declared fields, recursively preserving evidence value, unit, source, source priority, evidence type and provenance.
- Enums, mappings, lists and tuples are handled explicitly.
- Unknown Python object types remain rejected; they are not stringified.
- Non-finite numeric values remain rejected.
- The live aggregated medicine record is normalized once before both SQLite persistence and API response, ensuring the database and browser receive the same structured JSON representation.
- Updated the existing API serialization regression test to require structured ADMEEvidence serialization.
- Added four focused tests for nested evidence conversion, dataclass recursion, unknown-object rejection and non-finite number rejection.

## Regression results in this working copy
- Focused tests: **16 passed**
- Full pytest: **782 passed, 66 subtests passed**
- Full unittest: **773 tests, OK**

The environment emitted an unrelated artifact-tool spreadsheet warmup warning during Python startup; it did not affect either test runner's successful exit.

## Files
- `webapp/server.py`
- `test_web_application.py`
- `test_api_structured_evidence_serialization.py`

## Integration steps
1. Stop the currently running server with Ctrl+C in the VS Code terminal.
2. Extract this ZIP into the project root, preserving relative paths and overwriting `webapp/server.py` and `test_web_application.py`; add the new root-level test file.
3. Run:
   `py -m pytest -q`
   `py -m unittest discover -q`
4. Restart:
   `py main.py`
5. Search `acetaminophen` again. If the API returns a medicine profile, inspect whether the 3D viewer renders and whether it reports 3D or 2D coordinates.

## Scope limitation
This patch fixes the observed API serialization blocker. It does not yet establish actual browser rendering of the molecule. Group 2.1 remains open until the user confirms the browser displays and allows interaction with the structure.
