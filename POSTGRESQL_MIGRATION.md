# PostgreSQL persistence setup

Dhanvantari retains SQLite as its zero-configuration local/test backend. Set
`DATABASE_URL` (or `DHANVANTARI_DATABASE_URL`) to a PostgreSQL connection URL
in the deployment environment to select PostgreSQL.

## Setup

1. Provision a managed PostgreSQL database with TLS enabled.
2. Add `DATABASE_URL` as a secret in the application host. Do not commit it.
3. Install dependencies with `pip install -r requirements.txt` (includes
   psycopg 3 binary wheel).
4. Run `python -m database.migrate` as a release/pre-deploy command.
5. Start the application using the configured production server command.
6. Verify the database readiness endpoint and create/read/update a test profile.

## Notes

- PostgreSQL stores `profile_json` as JSONB; SQLite stores JSON text.
- The repository keeps its type-scoped identity rules and ambiguity behavior.
- SQLite is not suitable for ephemeral container filesystems or multi-instance
  production. Use managed PostgreSQL for persistent cloud deployment.
- A successful local SQLite test does not prove a remote PostgreSQL service is
  reachable. A real PostgreSQL integration test is still required before
  claiming production readiness.
