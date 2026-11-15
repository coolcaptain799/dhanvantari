"""RxNorm concept lookup errors must not leak provider exception details."""
from unittest.mock import patch

from engine.normalizer import get_drug_concepts, get_related_rxnorm_concepts


_PRIVATE_FAILURE = (
    "https://private.example/REST?api-key=secret-value "
    "Bearer top-secret private-response-fragment"
)


def _assert_sanitized(result):
    assert result["status"] == "error"
    rendered = str(result)
    for fragment in (
        "private.example",
        "api-key=secret-value",
        "Bearer top-secret",
        "private-response-fragment",
    ):
        assert fragment not in rendered


def test_related_concept_lookup_sanitizes_provider_exception():
    with patch("engine.normalizer._get_json", side_effect=RuntimeError(_PRIVATE_FAILURE)):
        result = get_related_rxnorm_concepts("12345")
    _assert_sanitized(result)


def test_drug_concept_lookup_sanitizes_provider_exception():
    with patch("engine.normalizer._get_json", side_effect=RuntimeError(_PRIVATE_FAILURE)):
        result = get_drug_concepts("example medicine")
    _assert_sanitized(result)
