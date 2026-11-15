"""Conservative, provenance-preserving clinical safety evidence assembly.

This module organizes regulatory label safety sections. It deliberately does
not infer severity, calculate patient risk, or treat missing sections as proof
that a medicine is safe.
"""

import re


_DAILYMED_SECTION_MAP = {
    "boxed_warning": {"boxed warning"},
    "contraindications": {"contraindications"},
    "warnings_and_precautions": {
        "warnings and precautions", "warnings", "precautions",
    },
    "adverse_reactions": {"adverse reactions"},
    "pregnancy": {"pregnancy"},
    "lactation": {"lactation", "nursing mothers"},
    "pediatric": {"pediatric use", "pediatric patients", "use in pediatric patients"},
    "geriatric": {"geriatric use", "geriatric patients", "use in geriatric patients"},
    "renal": {"renal impairment", "use in patients with renal impairment", "renal insufficiency"},
    "hepatic": {"hepatic impairment", "use in patients with hepatic impairment", "hepatic insufficiency"},
    "overdose": {"overdosage", "overdose"},
}

_OPENFDA_FIELD_MAP = {
    "boxed_warning": ("boxed_warning",),
    "contraindications": ("contraindications",),
    "do_not_use": ("do_not_use",),
    "warnings_and_precautions": ("warnings_and_precautions", "warnings", "precautions"),
    "adverse_reactions": ("adverse_reactions",),
    "pregnancy": ("pregnancy",),
    "pregnancy_lactation_combined": ("pregnancy_or_breast_feeding",),
    "lactation": ("lactation",),
    "pediatric": ("pediatric_use",),
    "geriatric": ("geriatric_use",),
    "renal": ("renal_impairment",),
    "hepatic": ("hepatic_impairment",),
    "special_populations_general": ("use_in_specific_populations",),
    "overdose": ("overdosage",),
}


def _as_text_values(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def _normal_heading(value):
    text = str(value or "").strip().lower()
    text = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _first(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _record_key(item):
    provenance = item.get("provenance", {})
    return (
        item.get("source"), provenance.get("label_set_id"),
        provenance.get("label_id"), item.get("domain"),
        item.get("section"), item.get("text"),
    )


def _dailymed_records(result):
    if not isinstance(result, dict) or result.get("status") != "success":
        return []
    sections = result.get("sections")
    if not isinstance(sections, list):
        return []
    metadata = result.get("label_metadata") if isinstance(result.get("label_metadata"), dict) else {}
    provenance = {
        "label_set_id": result.get("selected_setid"),
        "label_title": result.get("selected_title"),
        "label_version": metadata.get("spl_version"),
        "effective_date": metadata.get("effective_date"),
        "source_url": result.get("source_url"),
    }
    records = []
    for section in sections:
        if not isinstance(section, dict):
            continue
        heading = section.get("title")
        text = section.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        normalized = _normal_heading(heading)
        for domain, headings in _DAILYMED_SECTION_MAP.items():
            if normalized in headings:
                records.append({
                    "domain": domain,
                    "source": "DailyMed",
                    "section": str(heading or normalized),
                    "text": text.strip(),
                    "provenance": dict(provenance),
                    "scope": {"product_title": result.get("selected_title")},
                })
                break
    return records


def _openfda_records(result):
    if not isinstance(result, dict) or result.get("status") != "success":
        return []
    labels = result.get("labels")
    if not isinstance(labels, list):
        return []
    records = []
    for label in labels:
        if not isinstance(label, dict):
            continue
        provenance = {
            "label_set_id": _first(label.get("set_id") or label.get("spl_set_id")),
            "label_id": _first(label.get("id")),
            "label_version": _first(label.get("version")),
            "effective_date": _first(label.get("effective_time")),
            "application_number": _first(label.get("application_number")),
        }
        scope = {
            "generic_name": _first(label.get("generic_name")),
            "brand_name": _first(label.get("brand_name")),
            "manufacturer": _first(label.get("manufacturer_name")),
            "route": _first(label.get("route")),
            "product_ndc": _first(label.get("product_ndc")),
            "product_type": _first(label.get("product_type")),
        }
        for domain, fields in _OPENFDA_FIELD_MAP.items():
            seen_text = set()
            for field in fields:
                for text in _as_text_values(label.get(field)):
                    if text in seen_text:
                        continue
                    seen_text.add(text)
                    records.append({
                        "domain": domain,
                        "source": "openFDA",
                        "section": field,
                        "text": text,
                        "provenance": dict(provenance),
                        "scope": dict(scope),
                    })
    return records


def build_clinical_safety_intelligence(dailymed_result=None, openfda_result=None):
    """Build a JSON-safe, source-attributed view of label safety sections."""
    source_results = {
        "DailyMed": dailymed_result if isinstance(dailymed_result, dict) else {},
        "openFDA": openfda_result if isinstance(openfda_result, dict) else {},
    }
    records = _dailymed_records(source_results["DailyMed"])
    records.extend(_openfda_records(source_results["openFDA"]))

    deduplicated = []
    seen = set()
    for item in records:
        key = _record_key(item)
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append(item)

    source_status = {
        source: {
            "retrieval_status": result.get("status", "not_assessed"),
            "records_available": any(item["source"] == source for item in deduplicated),
        }
        for source, result in source_results.items()
    }
    successful_sources = sum(
        1 for result in source_results.values() if result.get("status") == "success"
    )
    failed_sources = sum(
        1 for result in source_results.values()
        if result.get("status") in {"error", "source_error", "retrieval_error", "timeout"}
    )
    by_domain = {}
    domain_names = list(dict.fromkeys(
        list(_DAILYMED_SECTION_MAP) + list(_OPENFDA_FIELD_MAP)
    ))
    for domain in domain_names:
        domain_records = [item for item in deduplicated if item["domain"] == domain]
        if domain_records:
            domain_status = "available"
        elif failed_sources and successful_sources:
            # One provider returning no matching section cannot establish
            # absence when another provider failed before it could be checked.
            domain_status = "not_assessed_due_to_partial_retrieval"
        elif failed_sources:
            domain_status = "not_assessed_due_to_retrieval_failure"
        elif successful_sources:
            domain_status = "not_found_in_retrieved_labels"
        else:
            domain_status = "not_assessed"
        by_domain[domain] = {
            "status": domain_status,
            "record_count": len(domain_records),
            "sources": sorted({item["source"] for item in domain_records}),
        }

    if deduplicated and failed_sources:
        # Some label evidence is usable, but the aggregate is not complete:
        # surface both the records and the retrieval gap rather than a plain
        # "available" status that could be mistaken for complete coverage.
        status = "partially_available_retrieval_incomplete"
    elif deduplicated:
        status = "available"
    elif failed_sources:
        # Partial provider success is still incomplete coverage. Do not let
        # one empty response mask a failed source in the aggregate status.
        status = "retrieval_incomplete"
    elif successful_sources == len(source_results):
        status = "no_safety_sections_found_in_retrieved_labels"
    else:
        status = "not_assessed"

    return {
        "schema_version": "1.0",
        "status": status,
        "records": deduplicated,
        "record_count": len(deduplicated),
        "coverage_by_domain": by_domain,
        "source_status": source_status,
        "interpretation_policy": {
            "source_text_preserved": True,
            "provenance_preserved_when_available": True,
            "missing_sections_are_not_negative_safety_findings": True,
            "no_severity_or_patient_specific_risk_inference": True,
            "product_scope_must_be_checked_before_applying_to_an_ingredient_or_patient": True,
            "same_label_content_across_sources_is_not_independent_confirmation": True,
        },
        "limitations": [
            "This layer organizes retrieved regulatory label text; it does not independently establish clinical truth.",
            "A missing section means it was not found in the retrieved label set, not that the risk is absent.",
            "Different product labels may have different routes, formulations, strengths, populations, and manufacturers.",
            "Clinical interpretation and patient-specific prescribing decisions require qualified review.",
        ],
    }
