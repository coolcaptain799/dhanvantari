# Dhanvantari — GitHub and deployment preparation

This package is prepared from the existing Dhanvantari canonical project. It retains the Python medicine engine, API, frontend assets, database layer and regression tests. It does not replace the application with a demo.

## Important deployment facts

- The current API is a Python `http.server` application (`python main.py`), not a FastAPI/Flask ASGI application.
- It is designed to run as a persistent Python process. Vercel Python Functions are request-scoped serverless functions and are not a drop-in host for this server.
- The Vercel Hobby plan is restricted to non-commercial personal use. Do not use it as Dhanvantari's commercial production deployment without a compliant plan and architecture.
- PostgreSQL is the recommended persistent database for hosted use. SQLite remains available for local development.
- A free-tier provider does not guarantee perpetual availability, uninterrupted uptime, or permanent free pricing.

## Upload to GitHub

1. Create a **private** GitHub repository named `Dhanvantari` initially.
2. Upload/extract the contents of this ZIP so that `main.py`, `engine/`, `database/`, `webapp/`, `Dockerfile`, and `docker-compose.yml` are at the repository root.
3. Do not upload `.env`, database files, `.venv`, caches, access tokens, or API credentials.
4. Keep the repository private until the security and licensing review is complete.

## Local Docker test

1. Install Docker Desktop.
2. Copy `.env.example` to `.env`.
3. Replace both example secrets with long random values. Do not commit `.env`.
4. Run `docker compose up --build`.
5. The container runs the database migration before starting the API.
6. The API listens on port 8000. The named PostgreSQL volume persists across container restarts.

## Runtime configuration

Required in remote/production mode:

- `DHANVANTARI_ENV=production`
- `DHANVANTARI_HOST=0.0.0.0`
- `DHANVANTARI_ALLOW_REMOTE=1`
- `DHANVANTARI_API_TOKEN` (at least 32 characters)
- `DHANVANTARI_SESSION_SECRET` (independent random secret, at least 32 UTF-8 bytes)
- `DHANVANTARI_WEB_PASSWORD` (browser sign-in password, at least 12 characters)
- `DATABASE_URL` (PostgreSQL DSN; do not use ephemeral SQLite storage for persistent hosted profiles)
- `DHANVANTARI_TLS_TERMINATED=1` when HTTPS is terminated by the trusted hosting proxy

Never place secrets in source code or commit them to GitHub. Configure them in the hosting provider's encrypted environment-variable settings.

## Health and migration

- Apply schema: `python -m database.migrate`
- Start service: `python main.py`
- The server's health/readiness routes and database health implementation should be verified against the chosen host and live PostgreSQL service before public launch.

## Scope of this package

This is a GitHub-ready deployment-preparation package, not a claim of public deployment. No cloud account was accessed, no repository was pushed, and no live PostgreSQL service was provisioned from this environment. Production release still requires host selection, secret configuration, remote integration tests, HTTPS, backup/restore verification, security review, and clinical/scientific validation.


## Production browser authentication

The public application shell does not contain or request the permanent API bearer token. In production, browser users sign in through `/api/auth/login`; the server issues an eight-hour, HMAC-signed, HttpOnly, SameSite=Strict session cookie. The cookie is Secure whenever `DHANVANTARI_ENV=production`. Use an independent `DHANVANTARI_SESSION_SECRET` of at least 32 UTF-8 bytes; the server now rejects shorter signing secrets.

Configure these secrets in the hosting provider (never commit them):

- `DHANVANTARI_API_TOKEN`: random secret with at least 32 characters; required by the production entrypoint and retained for trusted server-to-server bearer clients.
- `DHANVANTARI_WEB_PASSWORD`: browser sign-in password, at least 12 characters. If missing or too short, browser sign-in fails closed with HTTP 503.
- `DHANVANTARI_SESSION_SECRET`: independent random secret, recommended at least 32 characters. If omitted, the API token is used as the session-signing key.

Terminate HTTPS at the hosting provider. Do not expose production credentials in frontend configuration, query strings, logs, or repository files. Rotate the session secret to invalidate all existing browser sessions.


### Browser login abuse controls

The application applies a process-local throttle to browser sign-in: five incorrect passwords from the same client address within the 15-minute window trigger a 15-minute lockout and an HTTP 429 response with `Retry-After`. The throttle is intentionally bounded in memory and resets on process restart; it is not a substitute for provider-level WAF, reverse-proxy rate limiting, or distributed abuse controls when running multiple instances. Configure those controls at the hosting edge before broad public access. The session-signing secret must contain at least 32 UTF-8 bytes; a shorter configured value fails closed.


### Render Blueprint configuration

The checked-in `render.yaml` is a web-service blueprint only; it does not provision a PostgreSQL database. It generates separate API-token, browser-password and session-signing secrets, and deliberately declares `DATABASE_URL` as a dashboard-supplied secret. Before deploying, provision a managed PostgreSQL database, add its TLS-enabled connection URL as `DATABASE_URL`, and confirm `/api/health/ready` reports the database as ready. The free web-service plan may sleep and is not a production availability commitment. The login throttle is process-local, so configure hosting-edge rate limiting/WAF before public access.
