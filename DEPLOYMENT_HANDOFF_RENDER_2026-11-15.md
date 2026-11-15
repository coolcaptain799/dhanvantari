# Dhanvantari deployment handoff — Render + external PostgreSQL
Date: 2026-11-15
Target branch: `release/deployment-clinical-validation-2026-11-15`
Repository: `coolcaptain799/Dhanvantari`

## 1. Deployment boundary

The repository includes a Render Blueprint, Dockerfile, container entrypoint, PostgreSQL adapter and readiness endpoint. The checked-in Blueprint provisions a **free Render web service only**. It deliberately does not provision PostgreSQL; `DATABASE_URL` must be supplied by the operator.

**Do not deploy SQLite as the hosted database.** Render free web services have an ephemeral filesystem; SQLite data stored inside the container can disappear on restart, redeploy or spin-down. Use PostgreSQL and set `DATABASE_URL`.

This setup is suitable for a no-cost demonstration / evaluation only. It is not a durable production environment and must not hold patient-identifiable or clinical-care data.

## 2. Zero-cost demonstration topology

Recommended no-cost demonstration topology:

- Render Free Web Service: runs the existing Dockerfile and serves the application/API. Expect cold starts after inactivity and ephemeral local storage.
- External managed PostgreSQL free tier: use a provider whose current terms you have reviewed. Neon is a possible option; the application accepts a standard PostgreSQL URL through `DATABASE_URL`. A free database can suspend or throttle at plan quotas, so test cold-start/reconnect behavior.
- Do not use Render Free Postgres for durable records: Render's current documentation says Free Postgres expires 30 days after creation, is limited to 1 GB, and has no backups. Free Render web services spin down after 15 minutes idle and have ephemeral filesystems.

Current provider limits can change. Check the provider's own plan page before creating the database:
- Render free limitations: https://render.com/docs/free
- Render first deployment: https://render.com/docs/your-first-deploy
- Neon free-plan limits: https://neon.com/docs/introduction/free-tier
- Neon free-plan limits FAQ: https://neon.com/docs/introduction/free-tier

A free external database is still not a backup strategy. Export the database before any important change and verify restore separately.

### Current free-tier trade-offs (checked 2026-11-15)

| Provider | Relevant free-tier behavior | Dhanvantari implication |
|---|---|---|
| Render Web Service | Sleeps after 15 minutes idle; cold start can take about one minute; filesystem is ephemeral | Suitable for a demonstration, not persistent local-file storage or an uptime promise |
| Render Postgres | 1 GB; expires after 30 days; no backups on Free | Do not use for durable profile storage |
| Neon Postgres | 1 GB per project; 100 compute-unit hours and 5 GB public transfer per month; compute scales to zero after 5 minutes; compute suspends if monthly quotas are exhausted | A more suitable no-cost external Postgres candidate for a demo, but cold starts and quota-based unavailability must be expected |

Neon documents that Free-plan data remains stored when compute is suspended, but the database becomes unreachable until the quota resets or the plan changes. Its free tier includes only a short instant-restore history and one manual snapshot; export independent backups yourself. These limits are suitable only for a low-traffic demo with synthetic data, not dependable healthcare operations.

## 3. Render Blueprint deployment

1. Sign in to Render and connect the GitHub repository `coolcaptain799/Dhanvantari`.
2. Create a Blueprint from the repository and select the intended release branch. Do not select `main` unless the required release PRs have been merged and the exact deployed commit is confirmed.
3. Confirm the service is a Docker web service using the repository's `Dockerfile`.
4. Confirm health-check path is `/api/health/ready`.
5. Create an external PostgreSQL database (Neon or another provider) and copy its connection string using the provider's TLS/SSL connection option.
6. In Render service environment, set `DATABASE_URL` to that PostgreSQL connection string. Do not paste it into GitHub, source files, screenshots or chat.
7. Confirm the following Blueprint-generated variables exist. Do not manually expose their values:
   - `DHANVANTARI_ENV=production`
   - `DHANVANTARI_ALLOW_REMOTE=1`
   - `DHANVANTARI_HOST=0.0.0.0`
   - `DHANVANTARI_TLS_TERMINATED=1`
   - `DHANVANTARI_API_TOKEN` — random secret, at least 32 characters
   - `DHANVANTARI_SESSION_SECRET` — independent random secret, at least 32 UTF-8 bytes
   - `DHANVANTARI_WEB_PASSWORD` — strong sign-in password, at least 12 characters
   - `DATABASE_URL` — TLS-enabled PostgreSQL connection URL
8. Trigger deploy and inspect the complete build/start logs. The container entrypoint runs `python -m database.migrate` before `python main.py`; a migration failure should stop startup.
9. Confirm the service binds to Render's injected `PORT` on `0.0.0.0`. The app reads `PORT` and the container image has a fallback port of 8000.
10. Confirm the host reports healthy only after PostgreSQL is reachable and the `medicine_profiles` schema exists.

## 4. Post-deploy smoke test — do not skip

Use the public HTTPS URL only after deploy succeeds. Record timestamp, URL, commit SHA and results.

### Public process and database
- [ ] `GET /api/health` returns HTTP 200 and `status=ok`.
- [ ] `GET /api/health/ready` returns HTTP 200 and `status=ready`.
- [ ] If database is unavailable or schema is absent, readiness must not report ready.
- [ ] Confirm database backend is PostgreSQL; do not accept SQLite for hosted use.
- [ ] Confirm migration ledger and `medicine_profiles` table exist.

### Browser and authentication
- [ ] Root page loads over HTTPS.
- [ ] Unauthenticated browser sees the sign-in screen; protected application content is not exposed.
- [ ] Valid web password creates a session; invalid password is rejected.
- [ ] Session cookie is HttpOnly, SameSite=Strict and Secure on production HTTPS.
- [ ] Logout invalidates the session.
- [ ] Test five failed logins and verify the configured lockout; separately configure edge WAF/rate limiting because in-process throttling is not sufficient across multiple instances.
- [ ] Search `paracetamol`, `acetaminophen` and `ibuprofen`; confirm identity and profile rendering.
- [ ] Confirm missing ADMET/special-population evidence remains visibly unassessed.
- [ ] Test DDI pair and combination-product flows with synthetic examples only.
- [ ] Test refresh, direct navigation, browser console and mobile-width layout.

### Persistence and recovery
- [ ] Create only a synthetic test profile.
- [ ] Confirm it persists after service restart/redeploy.
- [ ] Export database before schema changes.
- [ ] Restore export into a separate test database and verify profile retrieval.
- [ ] Never use a free-tier service without understanding its suspension, retention, backup and deletion policies.

## 5. Security / privacy deployment rules

- Never commit `.env`, database URLs, API tokens, passwords, session secrets or patient data.
- Do not use real patient-identifiable data in this demo.
- Keep external HTTPS/TLS enabled; do not expose the service over plain HTTP.
- Use independent random secrets for API access, session signing and browser password.
- Rotate secrets if exposed; do not paste secrets into support chats or GitHub issues.
- Configure provider-level rate limiting/WAF and trusted-proxy handling before public use.
- Review logs for accidental credential or sensitive-data disclosure.
- Do not assume the existing process-local login throttling provides distributed protection.
- Do not treat the current authentication as a complete authorization, privacy or security review.

## 6. Scientific and clinical release boundary

The older inventory snapshot predates PR #28–#29 and must not be quoted as the current catalog count until regenerated on the release commit. PR #28 now organizes existing source-backed PK/ADME and PubChem toxicology evidence into ADMET evidence domains, while keeping computational prediction status `not_assessed`; this is not a computational ADMET prediction or clinical hazard assessment. PR #29 adds conservative catalog support-state labels and never assigns `complete_profile`. Dataset-only PubChem files remain distinct from complete medicine profiles.

Use `reports/CLINICAL_SCIENTIFIC_VALIDATION_MATRIX_2026-11-15.md` and `reports/SCIENTIFIC_SOURCE_REVIEW_ACETAMINOPHEN_IBUPROFEN_2026-11-15.md` as the current gap register. Do not present Dhanvantari as a medical device, clinical decision authority, prescribing system or clinically validated product. Demonstrate only as medicine information / evidence traceability using synthetic examples.

## 7. Current automated verification

At the current engineering checkpoint, main commit `369f985b7123f61f0ef40850c940c18dc48850c9` was verified by [GitHub Actions run #178](https://github.com/coolcaptain799/Dhanvantari/actions/runs/43722765468):
- 928 tests passed and 78 additional subtests passed.
- Python package compilation and browser JavaScript syntax validation passed.
- SQLite migration/profile persistence round trip passed.
- PostgreSQL 16 migration, JSONB persistence and identity lookup integration passed.

This verifies the repository and temporary CI databases only. No hosted deployment, live Render health, hosted PostgreSQL persistence or browser smoke test has been independently verified.

## 8. Go / no-go decision

**GO:** controlled public demo with synthetic data, HTTPS, external PostgreSQL, and clear “not clinically validated” disclosure after all smoke tests pass.

**NO-GO:** real patient data, patient-specific dosing, treatment recommendations, autonomous interaction clearance, production healthcare workflows, or claims of clinical validation until the independent clinical, privacy, security, operational and regulatory gates are closed.
