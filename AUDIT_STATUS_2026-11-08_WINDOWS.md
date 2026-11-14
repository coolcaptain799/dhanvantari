# Dhanvantari Windows Runtime Verification — 2026-11-08



## 1. Environment

- Operating System: Windows

- Python Version: 3.15.2

- Python Environment: Project-local `.venv`

- pip Version: 26.3

- Dependencies: Successfully installed from `requirements.txt`



## 2. Verification Results



### Full Unit Test Suite

Command:

`python -m unittest discover -v`



Result:

- Tests passed: 196/196

- Failures: 0

- Errors: 0

- Execution time: 0.761 seconds

- Overall status: PASS



### Safety Verification

Command:

`python tools\verify_safety.py`



Result:

- Total checks: 27

- Passed: 27

- Failed: 0

- Overall status: PASS



Breakdown:

- Synthetic mapping: 13/13

- Real DailyMed XML extraction: 12/12 (50 sections)

- Real-label aggregator mapping: 2/2 (pregnancy and lactation)



Important qualification:

Real-label checks verify extraction and mapping. They do not constitute complete clinical validation.



## 3. Runtime Observation

One `ResourceWarning` appeared during the HTTP 400 test (`Implicitly cleaning up <HTTPError 400: 'Bad Request'>`).



The test itself passed. No application source code was modified during this verification session. Track this warning for possible cleanup in a later maintenance step.



## 4. Verification Scope and Limitations

This verification confirms that the current project snapshot's unit/regression tests and safety extraction/mapping checks execute successfully on Windows with Python 3.15.2.



It does NOT establish:

- Live API reliability for RxNorm, DailyMed, PubChem, ChEMBL, WHO, or openFDA.

- Complete clinical correctness or clinical validation of extracted information.

- Complete medicine coverage.

- Production readiness.

- Successful PostgreSQL persistence; database persistence remains unimplemented.

- Complete browser-based UI testing.



## 5. Historical Audit

The earlier audit is preserved separately:



`AUDIT_STATUS_2026-11-07.md`



That document records the earlier isolated Python 3.13.5 audit. This Windows verification is an additional runtime checkpoint and does not replace the historical audit.



## 6. Change Control

- No application source files were modified during this verification session.

- Dependencies were installed in the project-local virtual environment.

- The historical 2026-11-07 audit was not modified.

- This document records the Windows verification performed on 2026-11-08.



**Final Windows Verification Status: PASS**



**196/196 unit tests passed.**

**27/27 safety checks passed.**

