"""Regression tests for generic-first product and combination identity handling."""
from unittest.mock import patch

from engine.identity_resolver import (
    _resolve_product_ingredients,
    build_cross_source_identity,
)


def test_product_ingredients_require_valid_complete_component_records():
    with patch(
        "engine.identity_resolver.get_related_rxnorm_concepts",
        return_value={
            "status": "success",
            "related_concepts": [
                {"rxnorm_id": "101", "name": "Ingredient A", "tty": "IN"},
                {"rxnorm_id": "102", "name": "Ingredient B", "tty": "IN"},
            ],
        },
    ):
        result = _resolve_product_ingredients("900")

    assert result["status"] == "success"
    assert [item["rxnorm_id"] for item in result["ingredients"]] == ["101", "102"]


def test_product_ingredients_fail_closed_on_malformed_component():
    with patch(
        "engine.identity_resolver.get_related_rxnorm_concepts",
        return_value={
            "status": "success",
            "related_concepts": [
                {"rxnorm_id": "101", "name": "Ingredient A", "tty": "IN"},
                {"rxnorm_id": None, "name": "Ingredient B", "tty": "IN"},
            ],
        },
    ):
        result = _resolve_product_ingredients("900")

    assert result["status"] == "incomplete"
    assert result["ingredients"] == []


def test_product_ingredients_fail_closed_when_component_list_is_empty():
    with patch(
        "engine.identity_resolver.get_related_rxnorm_concepts",
        return_value={"status": "success", "related_concepts": []},
    ):
        result = _resolve_product_ingredients("900")

    assert result["status"] == "incomplete"
    assert result["ingredients"] == []


def test_branded_single_ingredient_product_uses_generic_canonical_identity():
    resolution = {
        "status": "success",
        "type": "product_or_brand",
        "product_resolution": {
            "status": "success",
            "selected_product": {
                "rxnorm_id": "900",
                "name": "Brand X 500 MG Oral Tablet",
            },
            "ingredients": [
                {"rxnorm_id": "101", "name": "generic ingredient", "tty": "IN"},
            ],
            "ingredient_resolution_status": "success",
        },
    }
    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        return_value=resolution,
    ), patch(
        "engine.identity_resolver.get_pubchem_record",
        return_value={"status": "error"},
    ):
        result = build_cross_source_identity("Brand X 500 mg tablet")

    assert result["canonical"]["name"] == "generic ingredient"
    assert result["identifiers"]["rxnorm"] == "101"
    assert any(
        item["name"] == "Brand X 500 MG Oral Tablet"
        and item["relationship"] == "product"
        for item in result["names"]
    )
    assert result["sources"]["pubchem"]["search_name"] == "generic ingredient"


def test_combination_product_keeps_each_generic_component_and_skips_pubchem():
    resolution = {
        "status": "success",
        "type": "product_or_brand",
        "product_resolution": {
            "status": "success",
            "selected_product": {
                "rxnorm_id": "900",
                "name": "Brand Combination Tablet",
            },
            "ingredients": [
                {"rxnorm_id": "101", "name": "generic A", "tty": "IN"},
                {"rxnorm_id": "102", "name": "generic B", "tty": "IN"},
            ],
            "ingredient_resolution_status": "success",
        },
    }
    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        return_value=resolution,
    ), patch(
        "engine.identity_resolver.get_pubchem_record"
    ) as pubchem_lookup:
        result = build_cross_source_identity("Brand Combination tablet")

    pubchem_lookup.assert_not_called()
    assert result["canonical"]["name"] == "generic A + generic B"
    assert result["identifiers"]["rxnorm"] is None
    assert result["sources"]["rxnorm"]["resolution_scope"] == "combination_product"
    assert result["sources"]["pubchem"]["status"] == "not_applicable"
    assert {
        item["name"] for item in result["names"]
        if item["relationship"] == "component_ingredient"
    } == {"generic A", "generic B"}


def test_unresolved_product_does_not_promote_brand_as_canonical():
    resolution = {
        "status": "success",
        "type": "product_or_brand",
        "product_resolution": {
            "status": "success",
            "selected_product": {
                "rxnorm_id": "900",
                "name": "Brand Unresolved Tablet",
            },
            "ingredients": [],
            "ingredient_resolution_status": "incomplete",
        },
    }
    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        return_value=resolution,
    ):
        result = build_cross_source_identity("Brand Unresolved tablet")

    assert result["canonical"]["name"] is None
    assert result["identifiers"]["rxnorm"] is None
    assert result["sources"]["pubchem"]["status"] == "not_applicable"



def test_cross_source_combination_identity_flows_into_component_pair_ddi_analysis():
    from engine.combination_ddi import analyze_combination_ddi

    products = [
        {
            "status": "success",
            "type": "product_or_brand",
            "product_resolution": {
                "status": "success",
                "selected_product": {"rxnorm_id": "900", "name": "Brand Alpha"},
                "ingredients": [
                    {"rxnorm_id": "101", "name": "generic A", "tty": "IN"},
                    {"rxnorm_id": "102", "name": "generic B", "tty": "IN"},
                ],
                "ingredient_resolution_status": "success",
            },
        },
        {
            "status": "success",
            "type": "product_or_brand",
            "product_resolution": {
                "status": "success",
                "selected_product": {"rxnorm_id": "901", "name": "Brand Beta"},
                "ingredients": [
                    {"rxnorm_id": "201", "name": "generic C", "tty": "IN"},
                    {"rxnorm_id": "202", "name": "generic D", "tty": "IN"},
                ],
                "ingredient_resolution_status": "success",
            },
        },
    ]
    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        side_effect=products,
    ):
        perpetrator = build_cross_source_identity("Brand Alpha")
        affected = build_cross_source_identity("Brand Beta")

    rxnorm_ids = {
        "generic A": "101",
        "generic B": "102",
        "generic C": "201",
        "generic D": "202",
    }

    def component_resolver(name):
        return {
            "status": "resolved",
            "ddi_identity_eligible": True,
            "rxnorm": {"rxnorm_id": rxnorm_ids[name]},
        }

    evaluated = []
    result = analyze_combination_ddi(
        perpetrator,
        affected,
        identity_resolver=component_resolver,
        pair_evaluator=lambda pair, left, right: (
            evaluated.append((left, right))
            or {"status": "no_recommendations_identified", "evidence_count": 0}
        ),
    )

    assert result["analysis_complete"] is True
    assert result["pair_count"] == 4
    assert result["evaluated_pair_count"] == 4
    assert len(evaluated) == 8
    assert result["status"] == "no_recommendations_identified"
