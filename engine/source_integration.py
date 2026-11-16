"""Source registry and conservative retrieval-status reporting.

This module documents source roles and reports observed retrieval outcomes.
It deliberately does not infer clinical validity, evidence strength, or live
availability from a configured connector or a successful HTTP response.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


SOURCE_REGISTRY = {
    "RxNorm / Identity Resolver": {
        "provider": "NLM RxNorm",
        "role": "medication_identity_and_terminology",
        "base_url": "https://rxnav.nlm.nih.gov/REST",
        "depends_on": [],
        "limitations": ["Terminology resolution is not chemical-structure confirmation."],
    },
    "PubChem": {
        "provider": "NCBI PubChem PUG REST",
        "role": "chemical_identity_and_computed_descriptors",
        "base_url": "https://pubchem.ncbi.nlm.nih.gov/rest/pug",
        "depends_on": ["RxNorm / Identity Resolver"],
        "limitations": ["Name search candidates require identity validation."],
    },
    "PubChem PUG-View": {
        "provider": "NCBI PubChem PUG-View",
        "role": "curated_chemical_and_pharmacology_annotations",
        "base_url": "https://pubchem.ncbi.nlm.nih.gov/rest/pug_view",
        "depends_on": ["PubChem"],
        "limitations": ["Annotation availability does not establish clinical applicability."],
    },
    "ChEMBL": {
        "provider": "EMBL-EBI ChEMBL",
        "role": "bioactivity_and_target_records",
        "base_url": "https://www.ebi.ac.uk/chembl/api/data",
        "depends_on": ["RxNorm / Identity Resolver"],
        "limitations": ["Experimental activity and target records are not automatically clinical mechanisms or efficacy."],
    },
    "RxClass": {
        "provider": "NLM RxClass",
        "role": "drug_class_relationships",
        "base_url": "https://rxnav.nlm.nih.gov/REST/rxclass",
        "depends_on": ["RxNorm / Identity Resolver"],
        "limitations": ["Class relationships must remain tied to the requested RxCUI."],
    },
    "WHO ATC/DDD Index": {
        "provider": "WHO Collaborating Centre ATC/DDD Index",
        "role": "atc_classification_and_defined_daily_dose_reference",
        "base_url": "https://atcddd.fhi.no",
        "depends_on": ["RxClass"],
        "limitations": ["DDD is a drug-utilization technical unit, not a recommended or prescribed dose."],
    },
    "openFDA": {
        "provider": "US FDA openFDA Drug Label API",
        "role": "regulatory_label_retrieval",
        "base_url": "https://api.fda.gov/drug/label.json",
        "depends_on": ["RxNorm / Identity Resolver"],
        "limitations": ["Label content may overlap with DailyMed SPL content."],
    },
    "DailyMed": {
        "provider": "NLM DailyMed / FDA SPL",
        "role": "structured_regulatory_label_retrieval",
        "base_url": "https://dailymed.nlm.nih.gov/dailymed/services/v2",
        "depends_on": ["RxNorm / Identity Resolver"],
        "limitations": ["Label selection, ingredient scope, SPL version and effective date must be retained."],
    },
    "Experimental LogD Dataset": {
        "provider": "Bundled experimental LogD dataset",
        "role": "experimental_partition_observations",
        "base_url": None,
        "depends_on": ["PubChem", "ChEMBL"],
        "limitations": ["Observations require structure and identity matching; no clinical inference."],
    },
}

KNOWN_STATUSES = {
    "success", "not_found", "no_evidence", "not_applicable", "ambiguous",
    "error", "source_error", "retrieval_error", "timeout", "unknown",
    "not_assessed", "partial", "partial_success", "partially_assessed",
    "retrieval_incomplete",
}


def get_source_registry() -> dict[str, Any]:
    """Return a defensive copy of source metadata; no network calls are made."""
    return deepcopy(SOURCE_REGISTRY)


def build_source_integration_report(source_results: Any) -> dict[str, Any]:
    """Summarize actual source outcomes without treating retrieval as validation."""
    entries = source_results if isinstance(source_results, list) else []
    observed: list[dict[str, Any]] = []
    counts = {status: 0 for status in sorted(KNOWN_STATUSES)}

    for item in entries:
        if not isinstance(item, dict):
            continue
        name = str(item.get("source") or "Unknown source")
        raw_status = str(item.get("status") or "unknown").strip().lower()
        status = raw_status if raw_status in KNOWN_STATUSES else "unknown"
        counts[status] += 1
        registry = SOURCE_REGISTRY.get(name, {})
        observed.append({
            "source": name,
            "provider": registry.get("provider", name),
            "status": status,
            "error": item.get("error"),
            "retryable": item.get("retryable") if isinstance(item.get("retryable"), bool) else None,
            "source_url": item.get("source_url"),
            "source_base_url": registry.get("base_url"),
            "message": item.get("message"),
            "role": registry.get("role", "unregistered_source"),
            "depends_on": list(registry.get("depends_on", [])),
            "limitations": list(registry.get("limitations", [])),
        })

    total = len(observed)
    retrieved = counts["success"]
    failed = sum(counts[key] for key in ("error", "source_error", "retrieval_error", "timeout"))
    partial = sum(counts[key] for key in ("partial", "partial_success", "partially_assessed", "retrieval_incomplete"))
    return {
        "schema_version": "1.0",
        "status": "assessed" if total else "not_assessed",
        "source_count": total,
        "retrieved_count": retrieved,
        "error_count": failed,
        "failed_count": failed,
        "partial_count": partial,
        "ambiguous_count": counts["ambiguous"],
        "not_assessed_count": counts["not_assessed"],
        "status_counts": counts,
        "sources": observed,
        "interpretation_limits": [
            "Retrieval success does not establish scientific correctness or clinical validity.",
            "No evidence and not found are not equivalent to a negative clinical finding.",
            "openFDA and DailyMed may contain overlapping label lineage; do not count them as independent confirmation without provenance review.",
        ],
    }
