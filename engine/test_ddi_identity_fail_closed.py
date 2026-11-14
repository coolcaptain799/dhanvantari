"""Fail-closed regression tests for DDI partner identity resolution."""

from unittest.mock import patch

from engine.ddi_identity import resolve_ddi_identity
from engine.ddi_combination_resolver import resolve_ddi_combination


def test_combination_term_is_not_resolved_as_one_molecule():
    with patch("engine.ddi_identity.normalize_medicine") as rxnorm, patch(
        "engine.ddi_identity.get_pubchem_record"
    ) as pubchem:
        result = resolve_ddi_identity("drug alpha / drug beta")

    assert result["status"] == "requires_component_resolution"
    assert result["entity_type"] == "combination"
    assert result["components"] == ["drug alpha", "drug beta"]
    assert result["ddi_identity_eligible"] is False
    rxnorm.assert_not_called()
    pubchem.assert_not_called()


def test_combination_resolver_resolves_each_component_independently():
    with patch(
        "engine.ddi_combination_resolver.resolve_ddi_identity",
        side_effect=[
            {"status": "resolved", "ddi_identity_eligible": True},
            {"status": "unresolved", "ddi_identity_eligible": False},
        ],
    ) as resolve:
        result = resolve_ddi_combination(
            "drug alpha / drug beta",
            ["drug alpha", "drug beta"],
        )

    assert result["status"] == "partially_resolved"
    assert result["resolved_components"] == 1
    assert result["total_components"] == 2
    assert resolve.call_count == 2


def test_drug_class_and_exposure_terms_are_not_molecular_identities():
    for term in ("oral contraceptives", "cigarette smoking"):
        with patch("engine.ddi_identity.normalize_medicine") as rxnorm, patch(
            "engine.ddi_identity.get_pubchem_record"
        ) as pubchem:
            result = resolve_ddi_identity(term)

        assert result["status"] == "not_a_single_drug"
        assert result["ddi_identity_eligible"] is False
        rxnorm.assert_not_called()
        pubchem.assert_not_called()



def test_combination_component_with_resolved_but_ineligible_identity_is_not_counted():
    with patch(
        "engine.ddi_combination_resolver.resolve_ddi_identity",
        return_value={
            "status": "resolved",
            "ddi_identity_eligible": False,
            "message": "Structural identity conflict",
        },
    ):
        result = resolve_ddi_combination(
            "drug alpha / drug beta",
            ["drug alpha", "drug beta"],
        )

    assert result["status"] == "unresolved"
    assert result["resolved_components"] == 0
    assert result["total_components"] == 2


def test_combination_component_resolver_exception_fails_closed():
    with patch(
        "engine.ddi_combination_resolver.resolve_ddi_identity",
        side_effect=RuntimeError("private provider detail"),
    ):
        result = resolve_ddi_combination(
            "drug alpha / drug beta",
            ["drug alpha", "drug beta"],
        )

    assert result["status"] == "unresolved"
    assert result["resolved_components"] == 0
    assert all(
        item["identity"]["ddi_identity_eligible"] is False
        for item in result["components"]
    )
    assert "private provider detail" not in str(result)
