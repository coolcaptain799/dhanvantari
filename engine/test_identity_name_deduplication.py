"""Regression tests for stable, provenance-aware identity name aggregation."""
from engine.identity_resolver import add_name, create_empty_identity_record


def test_repeated_exact_name_evidence_is_deduplicated():
    record = create_empty_identity_record("Paracetamol")

    add_name(record, "Paracetamol", "RxNorm", "canonical")
    add_name(record, "  paracetamol  ", "RxNorm", "canonical")

    assert record["names"] == [
        {
            "name": "Paracetamol",
            "source": "RxNorm",
            "relationship": "canonical",
        }
    ]


def test_same_name_from_distinct_sources_preserves_provenance():
    record = create_empty_identity_record("Paracetamol")

    add_name(record, "Paracetamol", "RxNorm", "canonical")
    add_name(record, "Paracetamol", "PubChem", "common_name")

    assert len(record["names"]) == 2
    assert {item["source"] for item in record["names"]} == {"RxNorm", "PubChem"}


def test_same_name_and_source_with_distinct_relationships_are_preserved():
    record = create_empty_identity_record("Paracetamol")

    add_name(record, "Paracetamol", "RxNorm", "canonical")
    add_name(record, "Paracetamol", "RxNorm", "ingredient")

    assert [item["relationship"] for item in record["names"]] == [
        "canonical",
        "ingredient",
    ]


def test_repeated_pubchem_synonym_does_not_duplicate_name_entry():
    record = create_empty_identity_record("Paracetamol")

    add_name(record, "acetaminophen", "PubChem", "other")
    add_name(record, "ACETAMINOPHEN", "PubChem", "other")

    assert len(record["names"]) == 1
