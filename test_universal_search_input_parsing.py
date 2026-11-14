"""Regression tests for universal medicine search input parsing."""
from engine.normalizer import parse_medicine_input


def test_single_strength_is_preserved():
    result = parse_medicine_input("metformin 500 mg tablet")
    assert result["status"] == "success"
    assert result["detected_components"]["name_or_product"] == "metformin"
    assert result["detected_components"]["strength"] == "500 mg"
    assert result["detected_components"]["dosage_form"] == "tablet"


def test_combination_strengths_are_both_preserved():
    result = parse_medicine_input("amoxicillin clavulanate 500 mg + 125 mg tablet")
    components = result["detected_components"]
    assert components["name_or_product"] == "amoxicillin clavulanate"
    assert components["strength"] == "500 mg + 125 mg"
    assert components["dosage_form"] == "tablet"


def test_ratio_strength_is_preserved_as_one_expression():
    result = parse_medicine_input("amoxicillin clavulanate 500 mg/125 mg tablet")
    components = result["detected_components"]
    assert components["name_or_product"] == "amoxicillin clavulanate"
    assert components["strength"] == "500 mg/125 mg"


def test_brand_name_with_strength_and_form():
    result = parse_medicine_input("Augmentin 625 mg tablet")
    components = result["detected_components"]
    assert components["name_or_product"] == "Augmentin"
    assert components["strength"] == "625 mg"
    assert components["dosage_form"] == "tablet"


def test_medicine_name_without_strength_remains_unchanged():
    result = parse_medicine_input("atorvastatin")
    assert result["detected_components"]["name_or_product"] == "atorvastatin"
    assert result["detected_components"]["strength"] is None

def test_common_biologic_and_electrolyte_strength_units_are_preserved():
    insulin = parse_medicine_input("insulin 100 units/mL injection")
    assert insulin["detected_components"]["name_or_product"] == "insulin"
    assert insulin["detected_components"]["strength"] == "100 units/mL"
    assert insulin["detected_components"]["dosage_form"] == "injection"

    potassium = parse_medicine_input("potassium chloride 20 mEq/15 mL oral solution")
    assert potassium["detected_components"]["name_or_product"] == "potassium chloride"
    assert potassium["detected_components"]["strength"] == "20 mEq/15 mL"
    assert potassium["detected_components"]["dosage_form"] == "solution"


def test_international_unit_strength_is_preserved():
    result = parse_medicine_input("cholecalciferol 60000 IU capsule")
    components = result["detected_components"]
    assert components["name_or_product"] == "cholecalciferol"
    assert components["strength"] == "60000 IU"
    assert components["dosage_form"] == "capsule"


def test_non_text_search_input_returns_validation_error():
    for value in (None, 123, [], {}):
        result = parse_medicine_input(value)
        assert result["status"] == "error"



def test_unit_strength_aliases_and_bracketed_international_units_are_preserved():
    for query, expected in (
        ("insulin 100 UNT/1 ML injection", "100 UNT/1 ML"),
        ("insulin 100 U/mL injection", "100 U/mL"),
        ("cholecalciferol 60000 [IU] capsule", "60000 [IU]"),
    ):
        components = parse_medicine_input(query)["detected_components"]
        assert components["strength"] == expected


def test_decimal_comma_strength_is_preserved_without_changing_value():
    components = parse_medicine_input(
        "medicine 0,5 mmol/mL oral solution"
    )["detected_components"]
    assert components["name_or_product"] == "medicine"
    assert components["strength"] == "0,5 mmol/mL"
    assert components["dosage_form"] == "solution"
