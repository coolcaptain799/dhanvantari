import json
import socket
import urllib.error
from unittest.mock import Mock, patch

import pytest

from APIs.provider_errors import classify_provider_exception
from APIs import chembl, dailymed, openfda, pubchem, rxclass, rxnorm


@pytest.mark.parametrize(
    "exc, expected",
    [
        (socket.timeout("secret-token https://private.example"), "timeout"),
        (urllib.error.URLError("secret-token https://private.example"), "network_error"),
        (json.JSONDecodeError("secret-token", "{}", 0), "invalid_json"),
        (urllib.error.HTTPError("https://private.example?token=secret", 429, "limited", {}, None), "rate_limited"),
        (urllib.error.HTTPError("https://private.example?token=secret", 503, "private body", {}, None), "upstream_unavailable"),
        (urllib.error.HTTPError("https://private.example?token=secret", 404, "private body", {}, None), "not_found"),
    ],
)
def test_provider_error_classification_is_stable_and_sanitized(exc, expected):
    result = classify_provider_exception("TestSource", exc)
    assert result["error"] == expected
    assert "secret" not in str(result).lower()
    assert "private.example" not in str(result).lower()


def test_openfda_transport_failure_does_not_leak_url_or_token():
    with patch("APIs.openfda.urllib.request.urlopen", side_effect=urllib.error.URLError("token=SECRET")):
        result = openfda._get_json("https://private.example/?token=SECRET")
    assert result["status"] == "error"
    assert result["error"] == "network_error"
    assert "SECRET" not in str(result)
    assert "private.example" not in str(result)


def test_chembl_rejects_non_object_json_response():
    response = Mock()
    response.json.return_value = ["unexpected", "list"]
    with patch("APIs.chembl.requests.get", return_value=response):
        result = chembl._get_json("molecule/search.json")
    assert result["status"] == "error"
    assert result["error"] == "invalid_response"


def test_rxclass_rejects_non_object_json_response():
    response = Mock()
    response.json.return_value = ["unexpected", "list"]
    with patch("APIs.rxclass.requests.get", return_value=response):
        result = rxclass._get_json("rxclass/class/byRxcui.json")
    assert result["status"] == "error"
    assert result["error"] == "invalid_response"


def test_http_status_from_requests_is_classified_without_response_body():
    response = Mock()
    response.status_code = 429
    exc = __import__("requests").HTTPError("token=SECRET https://private.example", response=response)
    result = classify_provider_exception("TestSource", exc)
    assert result["error"] == "rate_limited"
    assert result["retryable"] is True
    assert "SECRET" not in str(result)

def test_pubchem_transport_failure_is_sanitized():
    with patch("APIs.pubchem.urllib.request.urlopen", side_effect=urllib.error.URLError("token=SECRET")):
        with pytest.raises(RuntimeError) as caught:
            pubchem._get_json("https://private.example/?token=SECRET")
    assert "SECRET" not in str(caught.value)
    assert "private.example" not in str(caught.value)


def test_dailymed_transport_failure_is_sanitized():
    with patch("APIs.dailymed.requests.get", side_effect=__import__("requests").Timeout("token=SECRET")):
        with pytest.raises(RuntimeError) as caught:
            dailymed._get_json("https://private.example/?token=SECRET")
    assert "SECRET" not in str(caught.value)
    assert "private.example" not in str(caught.value)


def test_rxnorm_transport_failure_is_sanitized():
    with patch("APIs.rxnorm.urllib.request.urlopen", side_effect=urllib.error.URLError("token=SECRET")):
        with pytest.raises(RuntimeError) as caught:
            rxnorm._get_json("https://private.example/?token=SECRET")
    assert "SECRET" not in str(caught.value)
    assert "private.example" not in str(caught.value)
