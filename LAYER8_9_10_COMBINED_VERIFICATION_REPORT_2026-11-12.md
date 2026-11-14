# Dhanvantari — Combined Layers 8, 9 and 10

Date: 2026-11-12
Baseline archive: `Dhanvantari_Canonical_Working(20261112-162430).zip`

## Baseline reproduced before changes
- `python -m pytest -q`: 771 passed, 66 subtests passed
- `python -m unittest discover -q`: 762 tests, OK

## Layer 8 — Unified medicine intelligence
- Added `engine/unified_medicine_profile.py`.
- Generates a stable, domain-level coverage summary for identity, molecular chemistry, physicochemical properties, physical properties, ADMET, PK, PD, clinical safety, clinical dosing, interactions, special populations and evidence provenance.
- Counts returned source statuses separately.
- Explicitly states that coverage is not clinical validity and missing data is not a negative finding.
- The `/api/medicine` response now attaches this summary for both live and cached profiles without overwriting source evidence.

## Layer 9 — API, database and interactive 3D frontend
- Connected the unified profile summary to the primary medicine UI.
- Added an interactive 3D molecular viewer using the already retrieved PubChem SDF record and 3Dmol.js.
- Reports the actual structure dimensionality and whether the source used a 2D fallback.
- Provides a SMILES fallback/status message when the structure or viewer library is unavailable.
- Fixed a recursive call inside `installDdiChecker()` that would recursively re-enter the installer when the page initialized.
- Existing database persistence and API contracts remain in place; summary is derived at response time and is not written back to the database.

## Layer 10 — Security and operational hardening
- Added Content-Security-Policy, Cross-Origin-Opener-Policy, X-Permitted-Cross-Domain-Policies and X-DNS-Prefetch-Control headers.
- Retained existing nosniff, frame denial, referrer and permissions policies.
- HSTS is emitted only when production mode and TLS termination are explicitly configured.
- Existing bearer-token enforcement, production token length guard, bounded request body parser, loopback default, bounded request timeout, threaded server and database readiness checks remain intact.
- External evidence text continues to be rendered as text rather than HTML.

## Regression results after patch
- `python -m pytest -q`: **778 passed, 66 subtests passed**
- `python -m unittest discover -q`: **769 tests, OK**
- `node --check webapp/static/app.js`: **passed**
- Python compilation of changed Python modules: **passed**
- Patch archive integrity (`zipfile.testzip`): **passed**

Seven new regression tests were discovered and passed by both pytest and unittest.

## Important verification limits
- The 3D viewer is wired to the real SDF field, but a live browser/CDN rendering session was not available in this automated environment. The viewer includes an explicit fallback state.
- External CDN availability is not certified; production deployments should self-host and pin the 3Dmol.js asset, or otherwise review and pin its integrity before release.
- This patch does not certify production deployment, penetration testing, load/concurrency, backup restoration, or clinical validity.
- Domain coverage is a data-presence summary, not an overall quality score or clinical conclusion.
- Existing live DailyMed requests can fail when DNS/network access is unavailable; local regression success does not certify provider availability.

## Integration
Extract this patch into the project root, preserving the included relative paths. Overwrite the listed existing files and add the new engine module and test file. Then run:

```powershell
py -m pytest -q
py -m unittest discover -q
```

Expected:
- 778 passed, 66 subtests passed
- 769 tests, OK
