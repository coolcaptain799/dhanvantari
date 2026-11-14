"""Fail-closed regression tests for medicine identity resolution."""
from unittest.mock import patch

from engine.identity_resolver import resolve_medication_identity


def test_rxnorm_transport_failure_does_not_fall_through_to_product_search():
    with patch(
        "engine.identity_resolver.resolve_ingredient_identity",
        return_value={"status": "error", "message": "RxNorm timeout"},
    ), patch(
        "engine.identity_resolver.resolve_product_identity"
    ) as product_lookup:
        result = resolve_medication_identity("example medicine")

    assert result["status"] == "error"
    assert result["type"] == "unresolved"
    assert result["resolution_stage"] == "ingredient_identity"
    assert result["message"] == "RxNorm timeout"
    product_lookup.assert_not_called()


def test_ambiguous_product_resolution_does_not_promote_a_product_identity():
    with patch(
        "engine.identity_resolver.resolve_ingredient_identity",
        return_value={"status": "not_applicable"},
    ), patch(
        "engine.identity_resolver.resolve_product_identity",
        return_value={
            "status": "ambiguous",
            "candidate_count": 2,
            "candidates": [
                {"rxnorm_id": "101", "name": "Example 10 mg Tablet"},
                {"rxnorm_id": "102", "name": "Example 20 mg Tablet"},
            ],
            "selected_product": None,
            "ingredients": [],
        },
    ):
        result = resolve_medication_identity("Example")

    assert result["status"] == "ambiguous"
    assert result["type"] == "product_or_brand"
    assert "product_rxnorm_id" not in result
    assert "rxnorm_id" not in result


def test_unresolved_product_ingredients_never_become_a_single_ingredient():
    with patch(
        "engine.identity_resolver.resolve_ingredient_identity",
        return_value={"status": "not_applicable"},
    ), patch(
        "engine.identity_resolver.resolve_product_identity",
        return_value={
            "status": "success",
            "selected_product": {
                "rxnorm_id": "201",
                "name": "Example 500 mg Oral Tablet",
            },
            "ingredients": [],
            "ingredient_resolution_status": "error",
            "input_components": {
                "strength": "500 mg",
                "dosage_form": "tablet",
            },
        },
    ):
        result = resolve_medication_identity("Example 500 mg tablet")

    assert result["status"] == "success"
    assert result["product_rxnorm_id"] == "201"
    assert result["resolution_scope"] == "multi_or_unresolved_ingredient_product"
    assert result.get("rxnorm_id") is None
    assert result.get("name") is None


def test_rxnorm_properties_transport_error_is_not_misreported_as_not_found():
    with patch(
        "engine.identity_resolver.build_identity_record",
        return_value={
            "status": "success",
            "rxnorm_id": "12345",
            "normalized_name": "Example ingredient",
        },
    ), patch(
        "engine.normalizer.get_rxnorm_properties",
        return_value={"status": "error", "message": "RxNorm properties timeout"},
    ):
        from engine.identity_resolver import resolve_ingredient_identity
        result = resolve_ingredient_identity("Example ingredient")

    assert result["status"] == "error"
    assert result["resolution_stage"] == "rxnorm_properties"
    assert result["rxnorm_id"] == "12345"
    assert result["message"] == "RxNorm properties timeout"


def test_genuine_missing_rxnorm_properties_remains_not_found():
    with patch(
        "engine.identity_resolver.build_identity_record",
        return_value={
            "status": "success",
            "rxnorm_id": "12345",
            "normalized_name": "Example ingredient",
        },
    ), patch(
        "engine.normalizer.get_rxnorm_properties",
        return_value={"status": "not_found", "message": "No properties"},
    ):
        from engine.identity_resolver import resolve_ingredient_identity
        result = resolve_ingredient_identity("Example ingredient")

    assert result["status"] == "not_found"
    assert result["rxnorm_id"] == "12345"


def test_pubchem_is_not_queried_for_combination_product_molecules():
    from engine.identity_resolver import build_cross_source_identity

    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        return_value={
            "status": "success",
            "type": "product_or_brand",
            "product_resolution": {
                "status": "success",
                "selected_product": {
                    "rxnorm_id": "900",
                    "name": "Example Combination Tablet",
                },
                "ingredients": [
                    {"rxnorm_id": "101", "name": "Ingredient A", "tty": "IN"},
                    {"rxnorm_id": "102", "name": "Ingredient B", "tty": "IN"},
                ],
                "ingredient_resolution_status": "success",
            },
        },
    ), patch(
        "engine.identity_resolver.get_pubchem_record"
    ) as pubchem_lookup:
        result = build_cross_source_identity("Example Combination Tablet")

    pubchem_lookup.assert_not_called()
    assert result["sources"]["pubchem"]["status"] == "not_applicable"
    assert result["sources"]["pubchem"]["search_name"] is None


def test_pubchem_is_not_queried_when_product_ingredient_resolution_failed():
    from engine.identity_resolver import build_cross_source_identity

    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        return_value={
            "status": "success",
            "type": "product_or_brand",
            "product_resolution": {
                "status": "success",
                "selected_product": {
                    "rxnorm_id": "901",
                    "name": "Example Product",
                },
                "ingredients": [],
                "ingredient_resolution_status": "error",
            },
        },
    ), patch(
        "engine.identity_resolver.get_pubchem_record"
    ) as pubchem_lookup:
        result = build_cross_source_identity("Example Product")

    pubchem_lookup.assert_not_called()
    assert result["sources"]["pubchem"]["status"] == "not_applicable"



def test_normalizer_provider_exception_details_are_sanitized():
    from engine.normalizer import normalize_medicine

    with patch(
        "engine.normalizer._get_json",
        side_effect=RuntimeError("PRIVATE_TOKEN https://private.example"),
    ):
        result = normalize_medicine("example medicine")

    assert result["status"] == "error"
    assert "PRIVATE_TOKEN" not in str(result)
    assert "private.example" not in str(result)


def test_cross_source_identity_exception_details_are_sanitized():
    from engine.identity_resolver import build_cross_source_identity

    with patch(
        "engine.identity_resolver.resolve_medication_identity",
        side_effect=RuntimeError("PRIVATE_TOKEN https://private.example"),
    ):
        result = build_cross_source_identity("example medicine")

    assert "PRIVATE_TOKEN" not in str(result)
    assert "private.example" not in str(result)
