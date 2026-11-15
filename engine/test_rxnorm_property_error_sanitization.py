"""RxNorm property retrieval failures must not expose raw exception details."""
from unittest.mock import patch

from engine.normalizer import get_rxnorm_properties


def test_rxnorm_property_failure_sanitizes_private_provider_details():
    with patch(
        "engine.normalizer._get_json",
        side_effect=RuntimeError(
            "failed https://private.example/rxcui?api-key=secret-value "
            "Bearer top-secret response-body-private"
        ),
    ):
        result = get_rxnorm_properties("12345")

    assert result["status"] == "error"
    rendered = str(result)
    for sensitive in (
        "private.example",
        "api-key=secret-value",
        "Bearer top-secret",
        "response-body-private",
    ):
        assert sensitive not in rendered
