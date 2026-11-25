"""Dependency-light HTTP application for the Dhanvantari medicine engine.

Run from the project root with:
    python -m webapp.server

The server supports bearer-token authentication in production mode and is
intended for controlled deployment only after the remaining security and
operational controls have been reviewed.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import fields, is_dataclass
from enum import Enum
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from http.cookies import SimpleCookie

from database.profile_repository import (
    get_profiles_by_identity,
    save_profile,
)
from engine.aggregator import aggregate_medicine_dict
from engine.source_integration import get_source_registry


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_QUERY_LENGTH = 160
DEFAULT_PROFILE_CACHE_TTL_HOURS = 24
DEFAULT_REQUEST_TIMEOUT_SECONDS = 15




SESSION_COOKIE_NAME = "dhanvantari_session"
SESSION_TTL_SECONDS = 8 * 60 * 60

LOGIN_FAILURE_LIMIT = 5
LOGIN_WINDOW_SECONDS = 15 * 60
_LOGIN_ATTEMPTS = {}
_LOGIN_ATTEMPTS_LOCK = threading.Lock()

def _login_rate_limit(client_key: str, now=None):
    """Return remaining lockout seconds, or zero when another attempt is allowed."""
    current = time.monotonic() if now is None else now
    with _LOGIN_ATTEMPTS_LOCK:
        # Bound memory even if an attacker rotates source addresses.
        expired = [key for key, value in _LOGIN_ATTEMPTS.items()
                   if current - value["window_start"] >= LOGIN_WINDOW_SECONDS
                   and current >= value["blocked_until"]]
        for key in expired:
            _LOGIN_ATTEMPTS.pop(key, None)
        state = _LOGIN_ATTEMPTS.get(client_key)
        if state is None:
            return 0
        if current < state["blocked_until"]:
            return max(1, int(state["blocked_until"] - current + 0.999))
        if current - state["window_start"] >= LOGIN_WINDOW_SECONDS:
            _LOGIN_ATTEMPTS.pop(client_key, None)
        return 0

def _record_login_failure(client_key: str, now=None):
    current = time.monotonic() if now is None else now
    with _LOGIN_ATTEMPTS_LOCK:
        state = _LOGIN_ATTEMPTS.get(client_key)
        if state is None or current - state["window_start"] >= LOGIN_WINDOW_SECONDS:
            state = {"window_start": current, "failures": 0, "blocked_until": 0.0}
        state["failures"] += 1
        if state["failures"] >= LOGIN_FAILURE_LIMIT:
            state["blocked_until"] = current + LOGIN_WINDOW_SECONDS
        _LOGIN_ATTEMPTS[client_key] = state
        return max(0, int(state["blocked_until"] - current + 0.999))

def _clear_login_failures(client_key: str):
    with _LOGIN_ATTEMPTS_LOCK:
        _LOGIN_ATTEMPTS.pop(client_key, None)


def _session_secret() -> bytes:
    secret = os.environ.get("DHANVANTARI_SESSION_SECRET", "")
    encoded = secret.encode("utf-8")
    return encoded if len(encoded) >= 32 else b""

def _make_session_token(now=None) -> str:
    secret = _session_secret()
    if not secret:
        raise RuntimeError("Browser session signing requires a secret of at least 32 bytes.")
    expires = int((now if now is not None else _utc_now()).timestamp()) + SESSION_TTL_SECONDS
    payload = str(expires).encode("ascii")
    signature = hmac.new(secret, payload, "sha256").digest()
    return base64.urlsafe_b64encode(payload + b"." + signature).decode("ascii").rstrip("=")

def _valid_session_token(token: str, now=None) -> bool:
    if not token or len(token) > 256 or not _session_secret():
        return False
    try:
        decoded = base64.urlsafe_b64decode((token + "=" * (-len(token) % 4)).encode("ascii"))
        payload, signature = decoded.split(b".", 1)
        expires = int(payload.decode("ascii"))
        current = int((now if now is not None else _utc_now()).timestamp())
        expected = hmac.new(_session_secret(), payload, "sha256").digest()
        return expires > current and hmac.compare_digest(signature, expected)
    except (ValueError, UnicodeError, TypeError):
        return False

def _cookie_value(header: str, name: str):
    cookie = SimpleCookie()
    try:
        cookie.load(header or "")
        morsel = cookie.get(name)
        return morsel.value if morsel else None
    except Exception:
        return None


def _to_json_compatible(value, path="$"):
    """Convert supported structured domain objects into strict JSON values.

    Dataclass evidence (including ADMEEvidence) is represented by its declared
    fields. Unknown object types are rejected rather than stringified, so
    scientific structure and provenance are never silently discarded.
    """
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not __import__("math").isfinite(value):
            raise ValueError(f"Non-finite numeric value at {path}")
        return value
    if isinstance(value, Enum):
        return _to_json_compatible(value.value, path)
    if is_dataclass(value) and not isinstance(value, type):
        return {
            item.name: _to_json_compatible(getattr(value, item.name), f"{path}.{item.name}")
            for item in fields(value)
        }
    if isinstance(value, Mapping):
        normalized = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"Non-string JSON object key at {path}")
            normalized[key] = _to_json_compatible(item, f"{path}.{key}")
        return normalized
    if isinstance(value, (list, tuple)):
        return [
            _to_json_compatible(item, f"{path}[{index}]")
            for index, item in enumerate(value)
        ]
    raise TypeError(f"Unsupported JSON value {type(value).__name__} at {path}")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value):
    """Parse an ISO timestamp, returning None when it is absent or invalid."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _cache_ttl():
    raw_value = os.environ.get(
        "DHANVANTARI_PROFILE_CACHE_TTL_HOURS",
        str(DEFAULT_PROFILE_CACHE_TTL_HOURS),
    )
    try:
        hours = float(raw_value)
    except (TypeError, ValueError):
        hours = DEFAULT_PROFILE_CACHE_TTL_HOURS
    return timedelta(hours=max(0.0, hours))


def _try_get_cached_profile_by_name(medicine_name):
    """Return one fresh, unambiguous name match across ingredient/product types.

    Name lookup is intentionally type-scoped in the repository. We inspect both
    scopes and only reuse a cache entry when exactly one fresh match exists.
    Stable RxNorm identity resolution remains the aggregator's responsibility.
    """
    matches = []
    try:
        for profile_type in ("active_ingredient", "product"):
            matches.extend(
                get_profiles_by_identity(
                    profile_type=profile_type,
                    canonical_name=medicine_name,
                )
            )
    except Exception:
        # Persistence must not prevent a live scientific lookup from running.
        return None

    fresh_matches = [match for match in matches if _cached_profile_is_fresh(match)]

    # This endpoint is generic-first: a medicine-name query must never reuse
    # a product-only cache entry as though it were an active-ingredient profile.
    # If both scopes match, the query is ambiguous and must be resolved live.
    if len(fresh_matches) != 1:
        return None

    only_match = fresh_matches[0]
    if only_match.get("profile_type") != "active_ingredient":
        return None

    return only_match.get("profile")


def _cached_profile_is_fresh(profile):
    """Reuse recent live profiles or explicitly curated partial repository profiles.

    Curated records are served with their partial/source-review status intact;
    they are not assigned a live verification timestamp and must not be
    interpreted as scientifically or clinically validated.
    """
    if not isinstance(profile, dict):
        return False
    record = profile.get("profile")
    if (
        isinstance(record, dict)
        and record.get("profile_origin") == "repository_curated"
        and record.get("profile_status") == "partial_source_review"
    ):
        return True
    verified_at = _parse_timestamp(profile.get("last_verified_at"))
    if verified_at is None:
        return False
    age = _utc_now() - verified_at
    return timedelta(0) <= age <= _cache_ttl()



def _try_save_aggregated_profile(record):
    """Persist only successfully resolved records with stable type-specific IDs."""
    if not isinstance(record, dict):
        return

    identity = record.get("identity")
    if not isinstance(identity, dict):
        return

    identity_type = identity.get("identity_type")
    profile_type = record.get("profile_type")
    resolution_scope = identity.get("resolution_scope")

    if profile_type not in ("active_ingredient", "product"):
        return
    if not isinstance(resolution_scope, str) or not resolution_scope.strip():
        return

    common = {
        "profile": record,
        "profile_type": profile_type,
        "resolution_scope": resolution_scope,
        "last_verified_at": _utc_now().isoformat(),
    }

    if profile_type == "active_ingredient" and identity_type == "ingredient":
        ingredient_rxnorm_id = identity.get("ingredient_rxnorm_id") or identity.get("rxnorm_id")
        canonical_name = (
            identity.get("generic_name")
            or identity.get("preferred_name")
            or identity.get("name")
        )
        if not ingredient_rxnorm_id or not canonical_name:
            return
        save_profile(
            **common,
            canonical_name=canonical_name,
            ingredient_rxnorm_id=ingredient_rxnorm_id,
            pubchem_cid=(record.get("chemistry") or {}).get("pubchem_cid"),
        )
        return

    if profile_type == "product" and identity_type == "product_or_brand":
        product_rxnorm_id = identity.get("product_rxnorm_id")
        canonical_name = (
            identity.get("product_name")
            or identity.get("preferred_name")
            or identity.get("generic_name")
        )
        if not product_rxnorm_id or not canonical_name:
            return
        save_profile(
            **common,
            canonical_name=canonical_name,
            product_rxnorm_id=product_rxnorm_id,
        )




def _compact_identity_payload(value):
    """Remove bulk synonym arrays from API-facing identity payloads.

    The resolver's complete result remains available to the in-process caller;
    this function creates a response-safe copy and does not mutate its input.
    """
    if isinstance(value, dict):
        compact = {}
        for key, item in value.items():
            normalized_key = str(key).strip().lower()
            if normalized_key in {"synonyms", "all_synonyms", "synonym_list"}:
                continue
            compact[key] = _compact_identity_payload(item)
        return compact
    if isinstance(value, list):
        return [_compact_identity_payload(item) for item in value]
    if isinstance(value, tuple):
        return [_compact_identity_payload(item) for item in value]
    return value


def _build_clinical_ddi_evidence_payload(pair_source_evidence):
    """Build a JSON-ready DDI evidence response without dropping pair outputs."""
    source = pair_source_evidence if isinstance(pair_source_evidence, dict) else {}
    return {
        "status": source.get("status", "retrieval_incomplete"),
        "source": "DailyMed",
        "partner_evidence": source.get("partners", {}),
        "clinical_pk_evidence": source.get(
            "clinical_pk_evidence",
            {
                "status": "not_available",
                "evidence_count": 0,
                "records": [],
                "interpretation_limit": "Clinical PK evidence was not returned by the retrieval pipeline.",
            },
        ),
        "evidence_attribution": source.get(
            "evidence_attribution",
            {"status": "not_available", "pairwise_conclusion": "not_established", "partners": {}},
        ),
        "interpretation_status": source.get(
            "interpretation_status", "pairwise_interpretation_pending"
        ),
        "interpretation_policy": source.get("interpretation_policy"),
        "interpretation": source.get(
            "interpretation",
            {"status": "not_available", "pairwise_conclusion": "not_established"},
        ),
    }



def _attach_unified_profile_summary(record):
    """Attach a derived domain-coverage summary without altering source evidence."""
    if not isinstance(record, dict):
        return record
    from engine.unified_medicine_profile import build_unified_medicine_profile_summary
    record["unified_profile_summary"] = build_unified_medicine_profile_summary(record)
    return record


class DhanvantariHandler(BaseHTTPRequestHandler):
    server_version = "Dhanvantari"
    sys_version = ""

    def setup(self):
        super().setup()
        try:
            self.connection.settimeout(DEFAULT_REQUEST_TIMEOUT_SECONDS)
        except (AttributeError, OSError):
            pass

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("X-Permitted-Cross-Domain-Policies", "none")
        self.send_header("X-DNS-Prefetch-Control", "off")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' https://3Dmol.org; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "connect-src 'self'; font-src 'self' data:; worker-src 'self' blob:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; "
            "form-action 'self'"
        )
        if (
            os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production"
            and os.environ.get("DHANVANTARI_TLS_TERMINATED", "0").strip().lower()
            in {"1", "true", "yes"}
        ):
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict) -> None:
        try:
            normalized_payload = _to_json_compatible(payload)
            body = json.dumps(
                normalized_payload, ensure_ascii=False, allow_nan=False
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            # Never silently stringify Python objects into clinical JSON. A
            # serialization defect is a server error, not valid evidence data.
            print(f"[Dhanvantari] JSON response serialization failure: {exc}")
            status = 500
            body = json.dumps({
                "status": "error",
                "message": "The server could not serialize its response safely.",
            }).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _api_authorized(self) -> bool:
        required = os.environ.get("DHANVANTARI_AUTH_REQUIRED", "0").strip().lower() in {"1", "true", "yes"} or os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production"
        if not required:
            return True
        expected = os.environ.get("DHANVANTARI_API_TOKEN", "")
        supplied = self.headers.get("Authorization", "")
        if expected and supplied.startswith("Bearer ") and hmac.compare_digest(supplied[7:].strip(), expected):
            return True
        session = _cookie_value(self.headers.get("Cookie", ""), SESSION_COOKIE_NAME)
        if _valid_session_token(session):
            return True
        self._send_json(401, {"status": "unauthorized", "message": "Sign in to access this API."})
        return False

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler contract
        parsed = urlparse(self.path)
        # The public application shell and its static assets must load before
        # API authentication is evaluated. Protecting these paths makes the
        # production UI itself inaccessible because browser assets must not
        # contain the server-side API bearer secret.
        if parsed.path in ("/", "/index.html"):
            index_path = STATIC_DIR / "index.html"
            self._send_bytes(200, index_path.read_bytes(), "text/html; charset=utf-8")
            return

        if parsed.path == "/assets/app.css":
            self._send_bytes(200, (STATIC_DIR / "app.css").read_bytes(), "text/css; charset=utf-8")
            return

        if parsed.path == "/assets/app.js":
            self._send_bytes(200, (STATIC_DIR / "app.js").read_bytes(), "text/javascript; charset=utf-8")
            return

        if parsed.path == "/api/auth/session":
            session = _cookie_value(self.headers.get("Cookie", ""), SESSION_COOKIE_NAME)
            auth_required = os.environ.get("DHANVANTARI_AUTH_REQUIRED", "0").strip().lower() in {"1", "true", "yes"} or os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production"
            self._send_json(200, {
                "status": "success",
                "authenticated": (not auth_required) or _valid_session_token(session),
                "auth_required": auth_required,
            })
            return

        # Liveness and readiness probes must remain reachable by the hosting
        # platform before a browser session exists. Keep readiness output
        # deliberately minimal: never expose DSNs, filesystem paths or driver
        # diagnostics on this unauthenticated endpoint.
        if parsed.path == "/api/health":
            self._send_json(200, {"status": "ok", "application": "Dhanvantari"})
            return

        if parsed.path == "/api/health/ready":
            try:
                from database.health import database_health
                from database.profile_repository import _database_path
                health = database_health(_database_path())
                ready = health.get("status") == "ready"
            except Exception:
                ready = False
            self._send_json(200 if ready else 503, {
                "status": "ready" if ready else "not_ready",
                "application": "Dhanvantari",
            })
            return

        if parsed.path.startswith("/api/") and not self._api_authorized():
            return

        if parsed.path == "/api/sources/registry":
            self._send_json(200, {
                "status": "success",
                "registry_version": "1.0",
                "live_availability_checked": False,
                "sources": get_source_registry(),
            })
            return

        if parsed.path == "/api/medicine":
            params = parse_qs(parsed.query, keep_blank_values=True)
            medicine_name = (params.get("q") or [""])[0].strip()

            if not medicine_name:
                self._send_json(400, {"status": "error", "message": "Enter a medicine name."})
                return

            if len(medicine_name) > MAX_QUERY_LENGTH:
                self._send_json(400, {
                    "status": "error",
                    "message": f"Medicine search must be {MAX_QUERY_LENGTH} characters or fewer.",
                })
                return

            try:
                # First try a type-scoped normalized-name lookup. This avoids
                # performing identity resolution twice on a cache miss: the
                # existing aggregator remains the single authority for resolving
                # identity and enriching the live medicine record.
                cached_record = _try_get_cached_profile_by_name(medicine_name)
                if cached_record is not None:
                    _attach_unified_profile_summary(cached_record)
                    self._send_json(200, {
                        "status": "success",
                        "query": medicine_name,
                        "record": cached_record,
                    })
                    return

                # The aggregator currently performs its own identity resolution.
                # This preserves its established scientific enrichment contract.
                record = aggregate_medicine_dict(medicine_name)
                if not isinstance(record, dict):
                    raise TypeError("Medicine engine returned an invalid record.")
                _attach_unified_profile_summary(record)
                # Normalize typed evidence records once at the API boundary so
                # persistence and HTTP output share the same structured JSON.
                record = _to_json_compatible(record)

                try:
                    _try_save_aggregated_profile(record)
                except Exception as persistence_error:
                    # A database write failure must not discard a valid live result.
                    print(f"[Dhanvantari] Profile persistence warning: {persistence_error}")

                self._send_json(200, {"status": "success", "query": medicine_name, "record": record})
            except Exception as exc:  # Keep server alive without leaking upstream or secret details.
                # Detailed exception text can contain provider URLs, identifiers or
                # credentials. Keep diagnostics server-side and return a stable,
                # non-sensitive error contract to API consumers.
                print(f"[Dhanvantari] Medicine lookup failed: {type(exc).__name__}")
                self._send_json(502, {
                    "status": "error",
                    "code": "MEDICINE_LOOKUP_FAILED",
                    "message": "The medicine engine could not complete this lookup.",
                })
            return

        self._send_json(404, {"status": "not_found", "message": "Endpoint not found."})

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler contract
        parsed = urlparse(self.path)
        if parsed.path == "/api/auth/login":
            expected = os.environ.get("DHANVANTARI_WEB_PASSWORD", "")
            if len(expected) < 12:
                self._send_json(503, {"status": "error", "message": "Browser sign-in is not configured by the deployment administrator."})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 4096:
                    raise ValueError("invalid body length")
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"status": "error", "message": "A valid JSON sign-in request is required."})
                return
            client_key = self.client_address[0] if self.client_address else "unknown"
            retry_after = _login_rate_limit(client_key)
            if retry_after:
                body = b'{"status":"error","message":"Too many sign-in attempts. Try again later."}'
                self.send_response(429)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Retry-After", str(retry_after))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            supplied = payload.get("password", "") if isinstance(payload, dict) else ""
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied, expected):
                retry_after = _record_login_failure(client_key)
                if retry_after:
                    body = b'{"status":"error","message":"Too many sign-in attempts. Try again later."}'
                    self.send_response(429)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Retry-After", str(retry_after))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self._send_json(401, {"status": "unauthorized", "message": "Incorrect sign-in password."})
                return
            _clear_login_failures(client_key)
            token = _make_session_token()
            secure = "; Secure" if (os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production" or os.environ.get("DHANVANTARI_TLS_TERMINATED", "0").lower() in {"1", "true", "yes"}) else ""
            body = b'{"status":"success","authenticated":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Set-Cookie", f"{SESSION_COOKIE_NAME}={token}; Path=/; Max-Age={SESSION_TTL_SECONDS}; HttpOnly; SameSite=Strict{secure}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/auth/logout":
            body = b'{"status":"success","authenticated":false}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            secure = "; Secure" if (os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production" or os.environ.get("DHANVANTARI_TLS_TERMINATED", "0").lower() in {"1", "true", "yes"}) else ""
            self.send_header("Set-Cookie", f"{SESSION_COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict{secure}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path.startswith("/api/") and not self._api_authorized():
            return

        if parsed.path == "/api/patient-context/assess":
            self._handle_patient_context_assessment()
            return

        if parsed.path == "/api/dosing/rule/validate":
            self._handle_dose_rule_request(calculate=False)
            return

        if parsed.path == "/api/dosing/calculate-preview":
            self._handle_dose_rule_request(calculate=True)
            return

        if parsed.path == "/api/regimen/safety-assess":
            self._handle_regimen_safety_assessment()
            return

        if parsed.path == "/api/medications/reconcile":
            self._handle_medication_reconciliation()
            return

        if parsed.path == "/api/medications/timeline":
            self._handle_medication_timeline()
            return

        if parsed.path == "/api/patient-medication-safety/assess":
            self._handle_patient_medication_safety()
            return

        if parsed.path == "/api/medications/evidence-quality":
            self._handle_medication_evidence_quality()
            return

        if parsed.path == "/api/medications/monitoring":
            self._handle_medication_monitoring()
            return

        if parsed.path == "/api/clinical-workflow/assess":
            self._handle_clinical_workflow_assessment()
            return

        if parsed.path == "/api/clinical-intelligence/assess":
            self._handle_unified_clinical_intelligence()
            return

        if parsed.path == "/api/ddi/combination-check":
            self._handle_combination_ddi_check()
            return

        if parsed.path != "/api/ddi/identity-check":
            self._send_json(404, {"status": "not_found", "message": "Endpoint not found."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {"status": "error", "message": "A valid Content-Length header is required."})
            return

        if content_length <= 0 or content_length > 8192:
            self._send_json(400, {
                "status": "error",
                "message": "Request body must be between 1 and 8192 bytes.",
            })
            return

        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"status": "error", "message": "Request body must contain valid UTF-8 JSON."})
            return

        if not isinstance(payload, dict):
            self._send_json(400, {"status": "error", "message": "JSON request body must be an object."})
            return

        perpetrator_drug = payload.get("perpetrator_drug")
        affected_drug = payload.get("affected_drug")

        if not isinstance(perpetrator_drug, str) or not perpetrator_drug.strip():
            self._send_json(400, {"status": "error", "message": "perpetrator_drug is required."})
            return
        if not isinstance(affected_drug, str) or not affected_drug.strip():
            self._send_json(400, {"status": "error", "message": "affected_drug is required."})
            return

        perpetrator_drug = perpetrator_drug.strip()
        affected_drug = affected_drug.strip()
        if len(perpetrator_drug) > MAX_QUERY_LENGTH or len(affected_drug) > MAX_QUERY_LENGTH:
            self._send_json(400, {
                "status": "error",
                "message": f"Each drug name must be {MAX_QUERY_LENGTH} characters or fewer.",
            })
            return

        try:
            # Resolve partner identities first, then retrieve and conservatively
            # interpret pair-attributed DailyMed label evidence.
            from engine.clinical_ddi_correlator import (
                resolve_and_correlate_clinical_ddi_evidence,
            )

            result = resolve_and_correlate_clinical_ddi_evidence(
                perpetrator_drug=perpetrator_drug,
                affected_drug=affected_drug,
                source_result={
                    "status": "not_queried",
                    "individual_interactions": [],
                },
            )

            from engine.clinical_ddi_pair_retrieval import (
                retrieve_pair_dailymed_evidence,
            )

            pair_source_evidence = retrieve_pair_dailymed_evidence(
                identity_resolution=result.get("identity_resolution"),
                perpetrator_drug=perpetrator_drug,
                affected_drug=affected_drug,
            )

            # Regulatory recommendation extraction is a separate evidence
            # channel. It must not be conflated with the DailyMed PK/mechanism
            # interpretation, and its own retrieval status/provenance is kept.
            from engine.clinical_ddi_recommendation_pipeline import (
                retrieve_pair_openfda_recommendations,
            )

            try:
                clinical_recommendations = retrieve_pair_openfda_recommendations(
                    identity_resolution=result.get("identity_resolution"),
                    perpetrator_drug=perpetrator_drug,
                    affected_drug=affected_drug,
                )
            except Exception as recommendation_error:
                clinical_recommendations = {
                    "status": "source_error",
                    "source": "openFDA",
                    "avoid_concomitant_use": [],
                    "dose_adjustment": [],
                    "monitoring": [],
                    "evidence_count": 0,
                    "source_message": "Recommendation retrieval failed; provider diagnostics were withheld.",
                    "interpretation_limit": (
                        "Recommendation retrieval failed; no negative interaction "
                        "conclusion can be drawn."
                    ),
                }

            from engine.clinical_ddi_evidence_confidence import (
                assess_clinical_ddi_evidence_support,
            )

            evidence_support = assess_clinical_ddi_evidence_support(
                result.get("identity_resolution"),
                pair_source_evidence,
                clinical_recommendations,
            )

            from engine.clinical_ddi_evidence_reconciliation import (
                reconcile_clinical_ddi_evidence,
            )

            clinical_evidence_reconciliation = reconcile_clinical_ddi_evidence(
                result.get("identity_resolution"),
                pair_source_evidence,
                clinical_recommendations,
            )

            identity_status = result.get("identity_status")
            if identity_status is None:
                identity_status = result.get("status", "identity_not_assessed")

            response = {
                "status": "success",
                "assessment_type": "molecular_identity_pair_check",
                "assessment_scope": "identity_and_pairwise_clinical_label_evidence",
                "query": {
                    "perpetrator_drug": perpetrator_drug,
                    "affected_drug": affected_drug,
                },
                "identity_status": identity_status,
                "identity_assessments": _compact_identity_payload(result.get("identity_resolution")),
                "identity_resolution": _compact_identity_payload(result.get("identity_resolution")),
                "structural_identity_verified": bool(
                    result.get("structural_identity_verified", False)
                ),
                "clinical_ddi_evidence": _build_clinical_ddi_evidence_payload(
                    pair_source_evidence
                ),
                "clinical_recommendations": clinical_recommendations,
                "evidence_support": evidence_support,
                "clinical_evidence_reconciliation": clinical_evidence_reconciliation,
            }
            self._send_json(200, response)
        except Exception as exc:
            print(f"[Dhanvantari] DDI identity assessment failed: {type(exc).__name__}")
            self._send_json(502, {
                "status": "error",
                "code": "DDI_IDENTITY_ASSESSMENT_FAILED",
                "message": "The DDI identity assessment could not be completed.",
            })
        return

    def _handle_combination_ddi_check(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {"status": "error", "message": "A valid Content-Length header is required."})
            return
        if content_length <= 0 or content_length > 8192:
            self._send_json(400, {"status": "error", "message": "Request body must be between 1 and 8192 bytes."})
            return
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"status": "error", "message": "Request body must contain valid UTF-8 JSON."})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"status": "error", "message": "JSON request body must be an object."})
            return
        perpetrator_name = payload.get("perpetrator_product")
        affected_name = payload.get("affected_product")
        for field, value in (("perpetrator_product", perpetrator_name), ("affected_product", affected_name)):
            if not isinstance(value, str) or not value.strip():
                self._send_json(400, {"status": "error", "message": field + " is required."})
                return
            if len(value.strip()) > MAX_QUERY_LENGTH:
                self._send_json(400, {"status": "error", "message": field + " exceeds the allowed length."})
                return
        try:
            from engine.identity_resolver import resolve_medication_identity
            from engine.combination_ddi import analyze_combination_ddi
            def resolve_product(name):
                resolution = resolve_medication_identity(name.strip())
                if not isinstance(resolution, dict) or resolution.get("status") != "success":
                    state = resolution.get("status", "error") if isinstance(resolution, dict) else "error"
                    return {"status": "unresolved", "resolution_status": state}
                if resolution.get("type") == "ingredient":
                    ingredient = {"rxnorm_id": resolution.get("rxnorm_id"), "name": resolution.get("name"), "tty": resolution.get("tty")}
                    return {"status": "success", "ingredient_resolution_status": "success", "ingredients": [ingredient]}
                product = resolution.get("product_resolution")
                if not isinstance(product, dict):
                    return {"status": "unresolved", "resolution_status": "product_identity_missing"}
                return {"status": product.get("status"), "ingredient_resolution_status": product.get("ingredient_resolution_status"), "ingredients": product.get("ingredients"), "product_resolution": product}
            result = analyze_combination_ddi(resolve_product(perpetrator_name), resolve_product(affected_name))
            result["query"] = {"perpetrator_product": perpetrator_name.strip(), "affected_product": affected_name.strip()}
            result["assessment_type"] = "component_wise_clinical_ddi"
            result["evidence_source"] = "openFDA"
            result["interpretation_limit"] = str(result.get("interpretation_limit") or "") + " Explicit label evidence only; no individualized clinical risk calculation or safety guarantee is provided."
            self._send_json(200 if result.get("analysis_complete") else 422, result)
        except Exception as exc:
            print("[Dhanvantari] Combination DDI assessment failed: " + type(exc).__name__)
            self._send_json(502, {"status": "error", "code": "COMBINATION_DDI_ASSESSMENT_FAILED", "message": "The combination DDI assessment could not be completed."})
        return

    def _handle_dose_rule_request(self, calculate: bool) -> None:
        """Validate an explicitly supplied dose rule or return a gated arithmetic preview."""
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {"status": "error", "message": "A valid Content-Length header is required."})
            return
        if content_length <= 0 or content_length > 65536:
            self._send_json(400, {"status": "error", "message": "Request body must be between 1 and 65536 bytes."})
            return
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"status": "error", "message": "Request body must contain valid UTF-8 JSON."})
            return
        expected = {"dose_rule", "patient_inputs"} if calculate else {"dose_rule"}
        if not isinstance(payload, dict) or set(payload) != expected:
            self._send_json(400, {"status": "error", "message": "Request must contain exactly: " + ", ".join(sorted(expected)) + "."})
            return
        try:
            from engine.clinical_dose_rule_validation import (
                DoseRuleValidationError, validate_dose_rule, calculate_dose_preview,
            )
            result = calculate_dose_preview(payload["dose_rule"], payload["patient_inputs"]) if calculate else validate_dose_rule(payload["dose_rule"])
        except DoseRuleValidationError as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"})
            return
        except Exception:
            self._send_json(500, {"status": "error", "message": "Dose-rule processing could not be completed."})
            return
        self._send_json(200, {"status": "success", "operation": "calculation_preview" if calculate else "rule_validation", "persistence": "not_persisted", "result": result})


    def _handle_regimen_safety_assessment(self) -> None:
        """Assess a supplied regimen against explicitly supplied structured evidence."""
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {"status": "error", "message": "A valid Content-Length header is required."})
            return
        if content_length <= 0 or content_length > 262144:
            self._send_json(400, {"status": "error", "message": "Request body must be between 1 and 262144 bytes."})
            return
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"status": "error", "message": "Request body must contain valid UTF-8 JSON."})
            return
        if not isinstance(payload, dict) or set(payload) - {"regimen", "safety_evidence", "ddi_assessment"} or "regimen" not in payload:
            self._send_json(400, {"status": "error", "message": "Request must contain regimen and may contain safety_evidence and ddi_assessment only."})
            return
        try:
            from engine.clinical_regimen_safety_guard import RegimenGuardError, assess_regimen
            result = assess_regimen(payload["regimen"], payload.get("safety_evidence"), payload.get("ddi_assessment"))
        except RegimenGuardError as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"})
            return
        except Exception:
            self._send_json(500, {"status": "error", "message": "Regimen safety assessment could not be completed."})
            return
        self._send_json(200, {"status": "success", "operation": "regimen_safety_assessment", "persistence": "not_persisted", "result": result})

    def _read_json_payload(self, max_bytes: int = 262144):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {"status": "error", "message": "A valid Content-Length header is required."})
            return None
        if length <= 0 or length > max_bytes:
            self._send_json(400, {"status": "error", "message": f"Request body must be between 1 and {max_bytes} bytes."})
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"status": "error", "message": "Request body must contain valid UTF-8 JSON."})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"status": "error", "message": "JSON request body must be an object."})
            return None
        return payload

    def _handle_medication_reconciliation(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        if set(payload) - {"medications", "as_of_date"} or "medications" not in payload:
            self._send_json(400, {"status": "error", "message": "Request requires medications and optionally as_of_date."}); return
        try:
            from engine.medication_reconciliation import reconcile_medications, MedicationReconciliationError
            result = reconcile_medications(payload["medications"], payload.get("as_of_date"))
        except MedicationReconciliationError as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "medication_reconciliation", "result": result})

    def _handle_medication_timeline(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        if set(payload) != {"medications", "window_start", "window_end"}:
            self._send_json(400, {"status": "error", "message": "Request requires medications, window_start and window_end."}); return
        try:
            from engine.medication_timeline import build_medication_timeline
            result = build_medication_timeline(payload["medications"], payload["window_start"], payload["window_end"])
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "medication_timeline", "result": result})

    def _handle_patient_medication_safety(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        allowed = {"medications", "safety_evidence", "ddi_assessment", "patient_context_summary", "as_of_date", "history_window"}
        if set(payload) - allowed or "medications" not in payload:
            self._send_json(400, {"status": "error", "message": "Request requires medications and accepts only structured evidence, a de-identified context summary, dates and history_window."}); return
        try:
            from engine.patient_medication_safety import assess_patient_medication_safety, PatientMedicationSafetyError
            result = assess_patient_medication_safety(**payload)
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "unified_patient_medication_safety", "result": result})

    def _handle_medication_evidence_quality(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        if set(payload) - {"medications", "evidence_records", "as_of_date"} or not {"medications", "evidence_records"}.issubset(payload):
            self._send_json(400, {"status": "error", "message": "Request requires medications and evidence_records; as_of_date is optional."}); return
        try:
            from engine.medication_evidence_quality import assess_medication_evidence_quality
            result = assess_medication_evidence_quality(**payload)
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "medication_evidence_quality", "result": result})

    def _handle_medication_monitoring(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        if set(payload) - {"monitoring_items", "as_of_date", "medication_ids"} or "monitoring_items" not in payload:
            self._send_json(400, {"status": "error", "message": "Request requires monitoring_items and optionally as_of_date and medication_ids."}); return
        try:
            from engine.medication_monitoring import assess_medication_monitoring
            result = assess_medication_monitoring(**payload)
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "medication_monitoring", "result": result})

    def _handle_clinical_workflow_assessment(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        allowed = {"medications", "evidence_records", "monitoring_items", "as_of_date", "review_status", "reviewer_role", "decision_notes"}
        if set(payload) - allowed or not {"medications", "evidence_records", "monitoring_items"}.issubset(payload):
            self._send_json(400, {"status": "error", "message": "Request requires medications, evidence_records and monitoring_items; workflow metadata is optional."}); return
        try:
            from engine.clinical_workflow_traceability import build_clinical_workflow
            result = build_clinical_workflow(**payload)
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "clinical_workflow_traceability", "result": result})

    def _handle_unified_clinical_intelligence(self) -> None:
        payload = self._read_json_payload()
        if payload is None: return
        allowed = {"medications", "evidence_records", "monitoring_items", "required_domains", "as_of_date"}
        required = {"medications", "evidence_records", "monitoring_items", "required_domains"}
        if set(payload) - allowed or not required.issubset(payload):
            self._send_json(400, {"status": "error", "message": "Request requires medications, evidence_records, monitoring_items and required_domains; as_of_date is optional."}); return
        try:
            from engine.unified_clinical_intelligence import assess_unified_clinical_intelligence
            result = assess_unified_clinical_intelligence(**payload)
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"status": "blocked", "message": str(exc), "persistence": "not_persisted"}); return
        self._send_json(200, {"status": "success", "operation": "unified_clinical_intelligence", "result": result})

    def _handle_patient_context_assessment(self) -> None:
        """Assess supplied context against an existing profile without persistence."""
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            self._send_json(400, {
                "status": "error",
                "message": "A valid Content-Length header is required.",
            })
            return

        if content_length <= 0 or content_length > 524288:
            self._send_json(400, {
                "status": "error",
                "message": "Request body must be between 1 and 524288 bytes.",
            })
            return

        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {
                "status": "error",
                "message": "Request body must contain valid UTF-8 JSON.",
            })
            return

        if not isinstance(payload, dict):
            self._send_json(400, {
                "status": "error",
                "message": "JSON request body must be an object.",
            })
            return

        allowed_fields = {"medicine_profile", "patient_context", "ddi_assessment"}
        required_fields = {"medicine_profile", "patient_context"}
        if not required_fields.issubset(payload) or not set(payload).issubset(allowed_fields):
            self._send_json(400, {
                "status": "error",
                "message": (
                    "Request must contain medicine_profile and patient_context, with optional "
                    "ddi_assessment. Do not include patient identifiers."
                ),
            })
            return

        medicine_profile = payload.get("medicine_profile")
        patient_context = payload.get("patient_context")
        ddi_assessment = payload.get("ddi_assessment")
        if not isinstance(medicine_profile, dict):
            self._send_json(400, {
                "status": "error",
                "message": "medicine_profile must be a JSON object.",
            })
            return
        if not isinstance(patient_context, dict):
            self._send_json(400, {
                "status": "error",
                "message": "patient_context must be a JSON object.",
            })
            return
        if ddi_assessment is not None and not isinstance(ddi_assessment, dict):
            self._send_json(400, {
                "status": "error",
                "message": "ddi_assessment must be a JSON object when supplied.",
            })
            return

        try:
            from engine.patient_context_intelligence import (
                PatientContextValidationError,
                build_patient_context_intelligence,
            )
            from engine.clinical_dosing_intelligence import assess_patient_dosing_context

            result = build_patient_context_intelligence(
                medicine_profile,
                patient_context,
                ddi_assessment=ddi_assessment,
            )
            dosing_result = assess_patient_dosing_context(medicine_profile, patient_context)
        except PatientContextValidationError as exc:
            self._send_json(400, {
                "status": "error",
                "message": str(exc),
            })
            return
        except Exception:
            self._send_json(500, {
                "status": "error",
                "message": "Patient-context evidence assessment could not be completed.",
            })
            return

        self._send_json(200, {
            "status": "success",
            "assessment_type": "patient_context_evidence_matching",
            "persistence": "not_persisted",
            "patient_context_intelligence": result,
            "clinical_dosing_context": dosing_result,
        })

    def log_message(self, format: str, *args) -> None:
        # Avoid logging query strings, which may contain medicine names or other
        # user-entered content. Keep method, path and status only.
        message = format % args
        try:
            request_line = self.requestline.split()
            safe_path = urlparse(request_line[1]).path if len(request_line) > 1 else "-"
            status = message.split('"')[-1].strip()
            method = request_line[0] if request_line else "-"
            print(f"[Dhanvantari] {method} {safe_path} {status}")
        except Exception:
            print("[Dhanvantari] request completed")


class DhanvantariHTTPServer(ThreadingHTTPServer):
    """Threaded server with bounded queue and clean thread shutdown."""
    request_queue_size = 64
    daemon_threads = True
    block_on_close = False


def create_server(host: str | None = None, port: int | None = None) -> ThreadingHTTPServer:
    bind_host = host or os.environ.get("DHANVANTARI_HOST", DEFAULT_HOST)
    bind_port = int(port if port is not None else os.environ.get("PORT", os.environ.get("DHANVANTARI_PORT", DEFAULT_PORT)))
    loopback_hosts = {"127.0.0.1", "localhost", "::1"}
    allow_remote = os.environ.get("DHANVANTARI_ALLOW_REMOTE", "0").strip().lower()
    remote_allowed = allow_remote in {"1", "true", "yes"}
    if bind_host not in loopback_hosts and not remote_allowed:
        raise RuntimeError(
            "Remote binding is disabled by default. Set DHANVANTARI_ALLOW_REMOTE=1 "
            "only after configuring authentication and network protections."
        )
    production_mode = os.environ.get("DHANVANTARI_ENV", "").strip().lower() == "production"
    if bind_host not in loopback_hosts or production_mode:
        token = os.environ.get("DHANVANTARI_API_TOKEN", "")
        if len(token) < 32:
            raise RuntimeError(
                "Remote or production mode requires DHANVANTARI_API_TOKEN with at least 32 characters."
            )
        os.environ["DHANVANTARI_AUTH_REQUIRED"] = "1"
    server = DhanvantariHTTPServer((bind_host, bind_port), DhanvantariHandler)
    server.timeout = DEFAULT_REQUEST_TIMEOUT_SECONDS
    return server


def main() -> None:
    host = os.environ.get("DHANVANTARI_HOST", DEFAULT_HOST)
    port = int(os.environ.get("PORT", os.environ.get("DHANVANTARI_PORT", DEFAULT_PORT)))
    server = create_server(host, port)
    print(f"Dhanvantari is running at http://{host}:{port}")
    print("Press Ctrl+C to stop the local development server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Dhanvantari...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()