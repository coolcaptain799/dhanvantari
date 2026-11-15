"""Read-only deployment configuration preflight for Dhanvantari.

This tool checks configuration and database readiness without printing secrets,
mutating data, running migrations, or claiming hosted/clinical validation.
"""
from __future__ import annotations

import argparse
import json
import os
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from database.connection import connect_database, database_backend
from database.health import database_health


TRUTHY = {"1", "true", "yes", "on"}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _truthy(value):
    return str(value or "").strip().casefold() in TRUTHY


def _read_migration_versions():
    """Read the migration ledger without exposing connection errors or DSNs."""
    try:
        with closing(connect_database()) as connection:
            rows = connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        return [
            str(row["version"] if hasattr(row, "keys") else row[0])
            for row in rows
        ]
    except Exception:
        return []


def evaluate_release_preflight(
    environ=None,
    *,
    database_status=None,
    migration_versions=None,
):
    """Return sanitized checks; never include secret values or database URLs."""
    env = dict(os.environ if environ is None else environ)
    host = str(env.get("DHANVANTARI_HOST", "127.0.0.1")).strip()
    allow_remote = _truthy(env.get("DHANVANTARI_ALLOW_REMOTE"))
    tls_terminated = _truthy(env.get("DHANVANTARI_TLS_TERMINATED"))
    dsn = env.get("DHANVANTARI_DATABASE_URL") or env.get("DATABASE_URL")
    backend = "postgresql" if isinstance(dsn, str) and dsn.startswith(("postgres://", "postgresql://")) else "sqlite"
    production = (
        str(env.get("DHANVANTARI_ENV", "")).strip().casefold() == "production"
        or allow_remote
        or host not in LOOPBACK
    )

    if database_status is None:
        database_status = database_health()
    if migration_versions is None:
        migration_versions = _read_migration_versions() if database_status.get("status") == "ready" else []

    checks = []

    def add(key, status, detail):
        checks.append({"check": key, "status": status, "detail": detail})

    add(
        "deployment_mode",
        "pass" if production else "warning",
        "production_configuration_detected" if production else "local_development_mode",
    )

    if production:
        add(
            "database_backend",
            "pass" if backend == "postgresql" else "fail",
            "PostgreSQL configured" if backend == "postgresql" else "production_requires_postgresql",
        )
        db_ready = database_status.get("status") == "ready"
        add(
            "database_readiness",
            "pass" if db_ready else "fail",
            "database_ready" if db_ready else "database_not_ready",
        )
        health_backend = database_status.get("backend")
        if db_ready and health_backend != backend:
            add("database_backend_consistency", "fail", "configured_and_connected_backends_differ")
        elif db_ready:
            add("database_backend_consistency", "pass", "configured_and_connected_backends_match")
        migrated = "001" in {str(value) for value in migration_versions}
        add(
            "database_migrations",
            "pass" if migrated else "fail",
            "required_migration_001_present" if migrated else "required_migration_001_missing",
        )

        api_token = env.get("DHANVANTARI_API_TOKEN", "")
        web_password = env.get("DHANVANTARI_WEB_PASSWORD", "")
        session_secret = env.get("DHANVANTARI_SESSION_SECRET", "")
        add(
            "api_token",
            "pass" if len(api_token) >= 32 else "fail",
            "minimum_32_characters_configured" if len(api_token) >= 32 else "api_token_missing_or_too_short",
        )
        add(
            "browser_password",
            "pass" if len(web_password) >= 12 else "fail",
            "minimum_12_characters_configured" if len(web_password) >= 12 else "web_password_missing_or_too_short",
        )
        session_ok = len(session_secret.encode("utf-8")) >= 32 and session_secret != api_token
        add(
            "session_signing_secret",
            "pass" if session_ok else "fail",
            "independent_secret_of_at_least_32_bytes_configured" if session_ok else "session_secret_missing_short_or_reused",
        )

        remote_ok = host in LOOPBACK or allow_remote
        add(
            "network_binding",
            "pass" if remote_ok else "fail",
            "binding_configuration_allowed" if remote_ok else "non_loopback_binding_requires_explicit_allow_remote",
        )
        add(
            "https_termination",
            "pass" if tls_terminated else "fail",
            "tls_termination_declared" if tls_terminated else "tls_termination_not_confirmed",
        )

        tls_db_ok = False
        if backend == "postgresql" and dsn:
            try:
                query = parse_qs(urlsplit(dsn).query)
                tls_db_ok = query.get("sslmode", [""])[0].casefold() in {
                    "require", "verify-ca", "verify-full",
                }
            except Exception:
                tls_db_ok = False
        add(
            "database_transport_tls",
            "pass" if tls_db_ok else "fail",
            "postgres_sslmode_confirmed" if tls_db_ok else "postgres_sslmode_require_or_stronger_required",
        )
    else:
        db_ready = database_status.get("status") == "ready"
        add(
            "local_database",
            "pass" if db_ready else "warning",
            "local_database_ready" if db_ready else "local_database_not_ready_or_not_configured",
        )
        add("production_secrets", "warning", "production_secrets_not_required_for_local_development")

    # These require operator/platform evidence and cannot be inferred from source
    # configuration or a green unit-test run.
    edge_confirmed = _truthy(env.get("DHANVANTARI_EDGE_RATE_LIMIT_CONFIRMED"))
    backup_confirmed = _truthy(env.get("DHANVANTARI_BACKUP_RESTORE_CONFIRMED"))
    add(
        "hosting_edge_protection",
        "pass" if edge_confirmed else "warning",
        "operator_confirmed" if edge_confirmed else "external_waf_rate_limit_review_pending",
    )
    add(
        "backup_restore_drill",
        "pass" if backup_confirmed else "warning",
        "operator_confirmed" if backup_confirmed else "backup_restore_drill_pending",
    )
    add("live_external_sources", "warning", "live_provider_availability_not_checked_by_preflight")
    add("independent_clinical_review", "warning", "independent_clinical_review_not_assessed")

    blockers = sum(item["status"] == "fail" for item in checks)
    warnings = sum(item["status"] == "warning" for item in checks)
    return {
        "audit_type": "read_only_deployment_preflight",
        "status": "configuration_blocked" if blockers else (
            "configuration_passed_with_pending_gates" if warnings else "configuration_passed"
        ),
        "production_mode": production,
        "database_backend": backend,
        "database_status": database_status.get("status", "unknown"),
        "migration_versions": [str(value) for value in migration_versions],
        "checks": checks,
        "blocker_count": blockers,
        "warning_count": warnings,
        "limitations": [
            "This preflight does not deploy the service or verify a public URL.",
            "It does not test live external medicine-data providers.",
            "It does not establish scientific correctness, clinical validation, regulatory compliance, or production certification.",
            "Hosting-edge protection and backup/restore require independent operator verification.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print sanitized JSON instead of a concise text report.")
    parser.add_argument("--output", type=Path, help="Optional path for a sanitized JSON report.")
    args = parser.parse_args()

    report = evaluate_release_preflight()
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    if args.json:
        print(rendered)
    else:
        print("DHANVANTARI RELEASE PREFLIGHT")
        print("=" * 36)
        print("Status:", report["status"])
        print("Mode:", "production" if report["production_mode"] else "local development")
        print("Database backend:", report["database_backend"])
        print("Database status:", report["database_status"])
        for item in report["checks"]:
            print(f"[{item['status'].upper()}] {item['check']}: {item['detail']}")
        print("-" * 36)
        print(f"Blockers: {report['blocker_count']} | Warnings: {report['warning_count']}")
        if args.output:
            print("Sanitized report:", args.output)
        print("NOTE: passing this preflight is not deployment, clinical, or production certification.")
    return 1 if report["blocker_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
