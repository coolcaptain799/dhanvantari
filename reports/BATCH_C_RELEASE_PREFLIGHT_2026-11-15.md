# Batch C — deployment release preflight and operational gates

Date: 2026-11-15

## Delivered

- Added a read-only release-preflight CLI for deployment configuration.
- Production checks cover PostgreSQL selection and readiness, migration ledger, remote binding, TLS termination, PostgreSQL SSL mode, API token length, browser password length and an independent session-signing secret.
- The report is sanitized: secret values, database URLs and hostnames are never printed.
- The tool does not run migrations, change configuration, mutate database contents or deploy the service.
- Operational gates that cannot be verified from source code are explicitly reported as pending: hosting-edge WAF/rate limits, backup/restore drill, live external-provider availability and independent clinical review.
- Added regression tests for valid and invalid production configurations and secret redaction.

## Run after the final project download

```powershell
python tools\release_preflight.py
```

To save a sanitized JSON report:

```powershell
python tools\release_preflight.py --json --output reports\release_preflight.json
```

## Interpretation

A zero-blocker result means only that the checked configuration and database readiness gates passed. It does not prove a live deployment, external-provider reliability, clinical validity, regulatory compliance, or production certification. Warnings remain until the relevant external/operator checks are completed.
