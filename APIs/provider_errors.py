"""Shared safe error classification for external medicine-data providers.

Never expose exception text, request URLs, response fragments, or credentials
in public provider results. Keep provider diagnostics in server-side logs.
"""
from __future__ import annotations

import json
import socket
import urllib.error


def classify_provider_exception(source: str, exc: BaseException) -> dict:
    """Return a stable, sanitized provider failure payload."""
    status = "error"
    code = "provider_error"
    retryable = False

    if isinstance(exc, (TimeoutError, socket.timeout)):
        code, message, retryable = "timeout", f"{source} request timed out.", True
    elif isinstance(exc, urllib.error.HTTPError):
        status_code = int(getattr(exc, "code", 0) or 0)
        if status_code == 404:
            return {"status": "not_found", "error": "not_found", "message": f"{source} returned no matching record.", "retryable": False}
        if status_code == 429:
            code, message, retryable = "rate_limited", f"{source} rate limit reached.", True
        elif status_code >= 500:
            code, message, retryable = "upstream_unavailable", f"{source} service is temporarily unavailable.", True
        else:
            code, message = "http_error", f"{source} returned an HTTP error."
    elif isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            code, message, retryable = "timeout", f"{source} request timed out.", True
        else:
            code, message, retryable = "network_error", f"{source} could not be reached.", True
    elif getattr(getattr(exc, "response", None), "status_code", None) is not None:
        status_code = int(exc.response.status_code)
        if status_code == 404:
            return {"status": "not_found", "error": "not_found", "message": f"{source} returned no matching record.", "retryable": False}
        if status_code == 429:
            code, message, retryable = "rate_limited", f"{source} rate limit reached.", True
        elif status_code >= 500:
            code, message, retryable = "upstream_unavailable", f"{source} service is temporarily unavailable.", True
        else:
            code, message = "http_error", f"{source} returned an HTTP error."
    elif isinstance(exc, json.JSONDecodeError):
        code, message = "invalid_json", f"{source} returned invalid JSON."
    else:
        # Requests JSON decoders and transport exceptions are classified by
        # stable type names only; exception strings can contain secret URLs.
        type_name = type(exc).__name__.lower()
        if "timeout" in type_name:
            code, message, retryable = "timeout", f"{source} request timed out.", True
        elif "connection" in type_name or "connectionerror" in type_name:
            code, message, retryable = "network_error", f"{source} could not be reached.", True
        elif "jsondecode" in type_name or "decodeerror" in type_name:
            code, message = "invalid_json", f"{source} returned invalid JSON."
        elif "httperror" in type_name or "httpstatus" in type_name:
            code, message = "http_error", f"{source} returned an HTTP error."

    return {
        "status": status,
        "error": code,
        "message": message,
        "retryable": retryable,
    }


def safe_http_status(source: str, status_code: int) -> dict:
    """Classify an HTTP status without exposing provider response content."""
    class _StatusError(Exception):
        pass
    error = _StatusError()
    error.__class__.__name__  # keep this helper intentionally side-effect free
    if status_code == 429:
        code, message, retryable = "rate_limited", f"{source} rate limit reached.", True
    elif status_code >= 500:
        code, message, retryable = "upstream_unavailable", f"{source} service is temporarily unavailable.", True
    else:
        code, message, retryable = "http_error", f"{source} returned an HTTP error.", False
    return {"status": "error", "error": code, "message": message, "retryable": retryable}


def safe_exception_message(source: str, exc: BaseException) -> str:
    """Return only a safe human-readable message for public provider output."""
    return classify_provider_exception(source, exc)["message"]
