"""Regression tests: evidence absence must not hide retrieval failures."""
from engine.aggregator import _merge_pharmacodynamics_source
from database.drug_record import DrugRecord


def _record():
    return DrugRecord()


def test_failed_chembl_and_empty_successful_dailymed_is_incomplete():
    record = _record()
    _merge_pharmacodynamics_source(record, "chembl", {"status": "error"})
    result = _merge_pharmacodynamics_source(
        record, "dailymed", {"status": "success", "pharmacodynamics": []}
    )
    assert result["status"] == "retrieval_incomplete"
    assert result["retrieval_status"] == "partial"
    assert result["source_assessment"]["failed_source_count"] == 1


def test_both_sources_successful_without_evidence_means_no_evidence():
    record = _record()
    _merge_pharmacodynamics_source(record, "chembl", {"status": "success", "mechanisms": [], "quantitative_activities": []})
    result = _merge_pharmacodynamics_source(
        record, "dailymed", {"status": "success", "pharmacodynamics": []}
    )
    assert result["status"] == "no_evidence"
    assert result["retrieval_status"] == "complete"


def test_evidence_survives_other_source_failure_with_partial_retrieval():
    record = _record()
    _merge_pharmacodynamics_source(
        record, "chembl",
        {"status": "success", "mechanisms": [{"mechanism": "example"}], "quantitative_activities": []},
    )
    result = _merge_pharmacodynamics_source(record, "dailymed", {"status": "error"})
    assert result["status"] == "available"
    assert result["retrieval_status"] == "partial"


def test_one_successful_source_without_evidence_is_partially_assessed():
    record = _record()
    result = _merge_pharmacodynamics_source(
        record, "chembl", {"status": "success", "mechanisms": [], "quantitative_activities": []}
    )
    assert result["status"] == "partially_assessed"
    assert result["retrieval_status"] == "partial"
