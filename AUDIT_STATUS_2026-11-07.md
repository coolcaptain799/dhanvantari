# Dhanvantari project audit status — 2026-11-07

## Scope of this snapshot

This is the complete source snapshot used for the current backend/API and cross-source integration audit. It includes the previously applied PubChem, openFDA, ChEMBL, RxNorm, WHO, product-identity, and evidence-integrity corrections, plus the latest RxNorm error-propagation correction.

## Latest correction in this audit round

### RxNorm service-error propagation

`engine/identity_resolver.py`
- A genuine error from ingredient identity resolution now stops product fallback.
- The result retains `status: error`, the input name, the resolution stage, and the original diagnostic message.
- This prevents a transient RxNorm transport/DNS failure from being replaced by a misleading product lookup result.

`test_product_identity_aggregation.py`
- Added a regression test proving that product fallback is not called after an ingredient identity service error and that the original error message is retained.

## Verification results

- Unit tests at the initial API audit checkpoint: **184/184 passed** (`python -m unittest discover`).
- Safety verification: **27/27 passed**, including extraction from the included abrocitinib DailyMed SPL XML (50 sections).
- Test discovery verification: passed (25 engine test modules found; 12 root-level scripts excluded by the discovery checker).
- Python syntax: **134/134 files compiled successfully**.
- JSON parsing: **11/11 files parsed successfully**.
- Core import checks: **19/19 passed**.
- ZIP integrity: verified when this snapshot was packaged.

## Important verification limitations

1. Live API verification is **not passed** in this environment. RxNorm failed with DNS resolution (`Temporary failure in name resolution`). The aggregator correctly preserved the failure and diagnostic message. Other source calls were not attempted because the canonical identity anchor was unavailable.
2. DailyMed live SPL-history retrieval also failed because `dailymed.nlm.nih.gov` could not be resolved. Local DailyMed XML extraction and mapping tests passed.
3. The compatibility audit ran under Python **3.13.5**, while the target project environment reported by the developer is Python **3.15.2**. Syntax and imports passed here, but a Python 3.15.2 runtime verification remains to be performed on the target machine.
4. The dependency audit environment did not have `psycopg` and `psycopg-binary` installed, although both are pinned in `requirements.txt`. This is an audit-environment dependency gap; it does not establish that the user's local virtual environment is missing them.
5. The later website/UI foundation is included in this snapshot: `main.py`, `webapp/server.py`, and `webapp/static/` provide the local development interface. PostgreSQL persistence is still not implemented.
6. Unit tests and extraction tests do not establish clinical correctness, complete source coverage, or live API reliability for every medicine.

## Previous verified corrections included in this snapshot

- PubChem: flattened chemistry properties to the fields consumed by the aggregator; explicit partial-enrichment status; preserve valid CID/chemistry when optional enrichment fails.
- openFDA: normalize brand-name list values; preserve product labels separately and avoid arbitrary product-label clinical text merges.
- ChEMBL: conservative molecule candidate selection; avoid arbitrary first-candidate selection when identity is ambiguous.
- RxNorm: conservative multi-RxCUI selection; unique exact official-name matching only; explicit ambiguity handling.
- WHO: explicit source statuses and conservative handling of multiple ATC/DDD matches.
- Product identity: preserve product and ingredient identities separately; only promote a unique ingredient for ingredient-level enrichment; do not run single-molecule enrichment for unresolved/combination products.
- Evidence handling: retain source provenance and distinguish missing, unavailable, ambiguous, and failed retrieval states.

## Running tests on Windows

From `C:\Users\jayan\medicine_ai`, run:

```bat
.venv_verify\Scripts\python.exe -m unittest discover
```

Use the Python interpreter from the project's intended virtual environment. Do not use the unrelated MGLTools Python 2.7 interpreter.

## Website/UI foundation — added after the API audit

### Implemented
- Replaced the startup-only `main.py` with an application entry point.
- Added a dependency-light local HTTP server in `webapp/server.py` using Python's standard library.
- Added a responsive browser interface in `webapp/static/` for medicine search, identity, classification, ADME, MoA, source statuses, and raw structured-record inspection.
- Added `/api/health` and `/api/medicine?q=...` endpoints.
- Added empty/oversized query validation and structured error responses.
- Uses DOM `textContent` for returned medicine values rather than injecting untrusted source data as HTML.
- Added five HTTP regression tests in `test_web_application.py`.

### Verification after UI foundation
- Complete unit-test suite: **189/189 passed**.
- Python compilation: **137/137 active Python files passed**.
- JSON parsing: **11/11 passed**.
- JavaScript syntax check: passed with Node.js in the audit environment.
- Local HTTP smoke tests: **5/5 passed**.

### Current limitations
- This is a local development interface, not a production deployment. It has no authentication, user accounts, rate limiting, or HTTPS configuration.
- PostgreSQL persistence is still not implemented. `psycopg` remains in requirements, but no active repository/schema workflow exists yet.
- Live RxNorm and DailyMed retrieval remain unverified in this audit environment due DNS resolution failures.
- The UI has not yet been visually/browser-tested on the user's Windows machine.


## Latest uploaded-project verification — 2026-11-07

The user supplied a newer complete `medicine_ai.zip`. It was extracted and audited in an isolated workspace; the user's active project was not modified.

### Results on the uploaded snapshot

- Full `unittest discover`: **189/189 passed**.
- Focused three-layer regression module (`engine.test_three_layer_completion`): **7/7 passed**.
- Python source compilation: **137/137 passed** under Python 3.13.5.
- JSON parsing: **11/11 passed**.
- ZIP integrity: passed.
- Website HTTP regression tests are included in the full suite (5 tests).
- The three-layer tests cover:
  - MoA source separation and explicit no-evidence behavior.
  - Evidence confidence not being assigned from API status alone; explicit safety-section classification.
  - Numbered DailyMed special-population, overdose, boxed-warning, and combined warnings/precautions headings.

### Three-layer plan status

The uploaded snapshot already contains `engine/test_three_layer_completion.py` and the numbered-heading alias logic in `engine/aggregator.py`. All seven focused tests pass. The original `three_layers_plan.json` hashes no longer match several source files because the source has changed since the plan was generated; therefore `apply_three_layers.py` correctly refuses to reapply the patch. No duplicate patch was applied.

### Remaining limitations

- Live API checks remain unverified in this environment because DNS resolution fails for DailyMed and previously for RxNorm.
- Runtime verification on the user's Python 3.15.2 Windows environment remains outstanding; this audit ran on Python 3.13.5.
- PostgreSQL persistence is not yet implemented.
- Browser rendering was demonstrated by the user, but broad cross-browser, mobile, and production security testing remain outstanding.
- Unit-test success does not establish clinical correctness or full medicine coverage.
