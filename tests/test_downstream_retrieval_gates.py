"""Identity prerequisite tests for dependent provider retrieval."""

from engine.aggregator import _build_downstream_retrieval_operations


def test_rxclass_is_not_scheduled_without_resolved_rxnorm_identifier():
    operations = _build_downstream_retrieval_operations(
        {"status": "success", "name": "example", "rxnorm_id": None},
        {"status": "success", "identity_status": "validated_name_match", "cid": 123},
    )

    assert "RxClass" not in operations
    assert "PubChem PUG-View" in operations


def test_rxclass_is_scheduled_only_for_successful_rxnorm_identity():
    operations = _build_downstream_retrieval_operations(
        {"status": "success", "rxnorm_id": "12345"},
        {"status": "no_evidence"},
    )

    assert list(operations) == ["RxClass"]
    function, args, kwargs = operations["RxClass"]
    assert args == ("12345",)
    assert kwargs == {}


def test_pubchem_pug_view_requires_validated_cid():
    for pubchem in (
        {"status": "success", "identity_status": "ambiguous", "cid": 123},
        {"status": "success", "identity_status": "inconclusive", "cid": 123},
        {"status": "error", "cid": 123},
        {"status": "success", "identity_status": "validated_name_match", "cid": None},
    ):
        operations = _build_downstream_retrieval_operations(
            {"status": "success", "rxnorm_id": "12345"},
            pubchem,
        )
        assert "PubChem PUG-View" not in operations


def test_both_downstream_sources_are_scheduled_with_valid_identity_gates():
    operations = _build_downstream_retrieval_operations(
        {"status": "success", "rxnorm_id": "12345"},
        {"status": "success", "identity_status": "validated_name_match", "cid": 1983},
    )

    assert list(operations) == ["RxClass", "PubChem PUG-View"]
    assert operations["RxClass"][1] == ("12345",)
    assert operations["PubChem PUG-View"][1] == (1983,)


def test_no_identity_prerequisites_produces_no_provider_requests():
    operations = _build_downstream_retrieval_operations(
        {"status": "error"},
        {"status": "error"},
    )

    assert operations == {}
