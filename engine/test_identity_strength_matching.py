"""Regression tests for exact strength matching in medicine product resolution."""
from engine.identity_resolver import _filter_product_candidates, _strength_matches


def test_strength_matching_requires_complete_numeric_token():
    assert _strength_matches("Example 5 mg Oral Tablet", "5 mg")
    assert not _strength_matches("Example 15 mg Oral Tablet", "5 mg")
    assert not _strength_matches("Example 50 mg Oral Tablet", "5 mg")
    assert not _strength_matches("Example 0.5 mg Oral Tablet", "5 mg")


def test_strength_matching_normalizes_microgram_symbols():
    assert _strength_matches("Example 5 µg Tablet", "5 mcg")
    assert _strength_matches("Example 5 μg Tablet", "5 ug")
    assert _strength_matches("Example 5 mcg Tablet", "5 µg")


def test_strength_matching_keeps_combination_strength_components_exact():
    assert _strength_matches("Example 500 mg / 125 mg Tablet", "500 mg / 125 mg")
    assert not _strength_matches("Example 500 mg / 250 mg Tablet", "500 mg / 125 mg")


def test_strength_matching_rejects_partial_combination_strength():
    # A single-component query must not resolve to one component of a
    # multi-ingredient product: doing so can attach the wrong clinical profile.
    assert not _strength_matches("Example 500 mg / 125 mg Tablet", "500 mg")
    assert not _strength_matches("Example 500 mg + 125 mg Tablet", "500 mg")
    assert _strength_matches("Example 500 mg Tablet", "500 mg")


def test_product_candidate_filter_requires_all_combination_strengths():
    concepts = [
        {"rxnorm_id": "1", "name": "Example 500 mg Oral Tablet", "tty": "SCD"},
        {"rxnorm_id": "2", "name": "Example 500 mg / 125 mg Oral Tablet", "tty": "SCD"},
    ]
    selected = _filter_product_candidates(concepts, requested_strength="500 mg")
    assert [item["rxnorm_id"] for item in selected] == ["1"]


def test_product_candidate_filter_does_not_accept_wrong_strength():
    concepts = [
        {"rxnorm_id": "1", "name": "Example 5 mg Oral Tablet", "tty": "SCD"},
        {"rxnorm_id": "2", "name": "Example 15 mg Oral Tablet", "tty": "SCD"},
    ]
    selected = _filter_product_candidates(concepts, requested_strength="5 mg")
    assert [item["rxnorm_id"] for item in selected] == ["1"]
