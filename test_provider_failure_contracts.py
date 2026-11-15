"""Contract tests for sanitized external medicine-provider failures."""
import json
import socket
import urllib.error

import pytest

from APIs.provider_errors import classify_provider_exception, safe_exception_message


@pytest.mark.parametrize(
    ("exception", "expected_error", "expected_status", "retryable"),
    [
        (TimeoutError("secret timeout URL https://private.example/token=abc"),
         "timeout", "error", True),
        (socket.timeout("private endpoint"), "timeout", "error", True),
        (urllib.error.URLError(socket.timeout("private endpoint")),
         "timeout", "error", True),
        (urllib.error.URLError("https://private.example/?api_key=secret"),
         "network_error", "error", True),
        (json.JSONDecodeError("bad JSON", "{secret}", 0),
         "invalid_json", "error", False),
    ],
)
def test_provider_transport_and_payload_failures_are_stable_and_sanitized(
    exception, expected_error, expected_status, retryable
):
    result = classify_provider_exception("RxNorm", exception)
    assert result["status"] == expected_status
    assert result["error"] == expected_error
    assert result["retryable"] is retryable
    serialized = str(result)
    assert "secret" not in serialized
    assert "private.example" not in serialized


@pytest.mark.parametrize(
    ("status_code", "expected_status", "expected_error", "retryable"),
    [
        (404, "not_found", "not_found", False),
        (429, "error", "rate_limited", True),
        (500, "error", "upstream_unavailable", True),
        (503, "error", "upstream_unavailable", True),
        (400, "error", "http_error", False),
    ],
)
def test_provider_http_statuses_have_explicit_semantics(
    status_code, expected_status, expected_error, retryable
):
    exception = urllib.error.HTTPError(
        "https://private.example/resource?api_key=secret",
        status_code,
        "private server response",
        hdrs=None,
        fp=None,
    )
    result = classify_provider_exception("PubChem", exception)
    assert result["status"] == expected_status
    assert result["error"] == expected_error
    assert result["retryable"] is retryable
    assert "private.example" not in str(result)
    assert "secret" not in str(result)
    assert "private server response" not in str(result)


def test_requests_style_http_errors_are_classified_without_exposing_body():
    class Response:
        status_code = 503

    class ProviderHTTPError(Exception):
        response = Response()

    result = classify_provider_exception(
        "DailyMed", ProviderHTTPError("https://private.example/?token=secret")
    )
    assert result == {
        "status": "error",
        "error": "upstream_unavailable",
        "message": "DailyMed service is temporarily unavailable.",
        "retryable": True,
    }


def test_safe_message_never_uses_raw_exception_text():
    message = safe_exception_message(
        "ChEMBL", RuntimeError("password=secret; https://internal.example/private")
    )
    assert message == "ChEMBL request failed."
    assert "secret" not in message
    assert "internal.example" not in message


def test_unknown_provider_exception_returns_generic_safe_failure():
    result = classify_provider_exception(
        "WHO ATC", RuntimeError("database password=secret")
    )
    assert result["error"] == "provider_error"
    assert result["retryable"] is False
    assert result["message"] == "WHO ATC request failed."
    assert "secret" not in str(result)
