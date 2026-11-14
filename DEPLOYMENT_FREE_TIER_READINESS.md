# Dhanvantari external deployment readiness (pilot)

## Included
- Docker image definition for the existing Python HTTP API and static web app.
- Render Blueprint candidate (`render.yaml`) with generated bearer token.
- `PORT` support for platforms that inject the listening port.
- `DHANVANTARI_DATABASE_PATH` support so the SQLite file can be placed on an explicitly mounted writable volume.
- Schema bootstrap on container start and existing `/api/health` endpoint.

## Important free-tier limitation
The Render free web service filesystem is ephemeral and free instances do not provide a persistent disk. Therefore this Blueprint is suitable only for a disposable demonstration unless the database is moved to a separately managed persistent database. Do not store production user or clinical workflow data in this SQLite deployment. Free-tier availability, quotas, sleep behavior and provider terms can change.

SQLite is single-instance storage. Do not horizontally scale this service or run multiple API replicas against the same SQLite file. Before production use, implement and validate a PostgreSQL repository/driver migration, backup/restore, migrations, rate limiting, observability, TLS/domain configuration and secrets rotation.

## Deploy candidate
1. Push this project to a Git repository.
2. Create a Render Blueprint from the repository and review the generated secret.
3. Deploy only as a disposable pilot; test `/api/health` and `/api/health/ready`.
4. Keep API calls authenticated with `Authorization: Bearer <DHANVANTARI_API_TOKEN>` in production.

## Local container check
`docker build -t dhanvantari:pilot .`
`docker run --rm -p 8000:8000 -e DHANVANTARI_API_TOKEN=<32+ character secret> -e PORT=8000 dhanvantari:pilot`

This is deployment packaging, not a claim that a public deployment has already been created. Provider account authorization and final persistent database selection remain necessary.
