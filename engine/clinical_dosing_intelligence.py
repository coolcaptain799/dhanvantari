"""Evidence-first extraction and contextual matching of regulatory dosing text.

This module structures label statements; it does not calculate or prescribe a
patient-specific regimen. Numeric expressions are retained as source anchors,
not interpreted as independently validated dose instructions.
"""
from __future__ import annotations

import hashlib
import json
import re

_DAILYMED_HEADINGS = {
    "dosage_and_administration": {
        "dosage and administration", "dose and administration", "dosage",
    },
    "dosage_forms_and_strengths": {"dosage forms and strengths", "how supplied"},
    "renal_dosing": {"dosage in patients with renal impairment", "renal impairment"},
    "hepatic_dosing": {"dosage in patients with hepatic impairment", "hepatic impairment"},
    "pediatric_dosing": {"pediatric use", "dosage in pediatric patients", "pediatric patients"},
    "geriatric_dosing": {"geriatric use", "dosage in geriatric patients", "geriatric patients"},
    "pregnancy_dosing": {"pregnancy"},
    "lactation_dosing": {"lactation", "nursing mothers"},
}
_OPENFDA_FIELDS = {
    "dosage_and_administration": ("dosage_and_administration",),
    "dosage_forms_and_strengths": ("dosage_forms_and_strengths",),
    "renal_dosing": ("renal_impairment",),
    "hepatic_dosing": ("hepatic_impairment",),
    "pediatric_dosing": ("pediatric_use",),
    "geriatric_dosing": ("geriatric_use",),
    "pregnancy_dosing": ("pregnancy", "pregnancy_or_breast_feeding"),
    "lactation_dosing": ("lactation", "pregnancy_or_breast_feeding"),
}
_DOSE_TOKEN = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mcg|μg|mg|g|kg|mL|ml|units?|IU|mmol|%)\b", re.I)
_ROUTE_TERMS = ("oral", "intravenous", "iv", "intramuscular", "im", "subcutaneous", "sc", "topical", "inhalation", "intranasal", "ophthalmic", "otic", "rectal", "transdermal")


def _first(value):
    return value[0] if isinstance(value, list) and value else value


def _texts(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    return [v.strip() for v in value if isinstance(v, str) and v.strip()]


def _heading(value):
    value = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s*", "", str(value or "").lower())
    return re.sub(r"\s+", " ", value).strip()


def _record(domain, source, section, text, provenance, scope):
    tokens = list(dict.fromkeys(_DOSE_TOKEN.findall(text)))
    lower = text.lower()
    routes = [term for term in _ROUTE_TERMS if re.search(r"\b" + re.escape(term) + r"\b", lower)]
    features = {
        "dose_quantity_tokens": tokens,
        "frequency_language_present": bool(re.search(r"\b(once|twice|daily|every\s+\d+|q\d+h|weekly|monthly)\b", lower)),
        "duration_language_present": bool(re.search(r"\b(for\s+\d+\s+days?|duration|until|continue)\b", lower)),
        "maximum_dose_language_present": bool(re.search(r"\b(maximum|max dose|not exceed|up to)\b", lower)),
        "titration_language_present": bool(re.search(r"\b(titrate|titration|increase gradually|dose escalation)\b", lower)),
        "loading_or_maintenance_language_present": bool(re.search(r"\b(loading dose|maintenance dose)\b", lower)),
        "routes_mentioned": routes,
    }
    key = json.dumps([source, domain, section, text, provenance, scope], sort_keys=True, default=str)
    return {
        "evidence_id": "dose-" + hashlib.sha256(key.encode()).hexdigest()[:16],
        "domain": domain, "source": source, "section": section, "text": text,
        "provenance": provenance, "scope": scope, "extracted_features": features,
    }


def build_clinical_dosing_intelligence(dailymed_result=None, openfda_result=None):
    records = []
    dailymed = dailymed_result if isinstance(dailymed_result, dict) else {}
    if dailymed.get("status") == "success" and isinstance(dailymed.get("sections"), list):
        meta = dailymed.get("label_metadata") if isinstance(dailymed.get("label_metadata"), dict) else {}
        prov = {"label_set_id": dailymed.get("selected_setid"), "label_title": dailymed.get("selected_title"), "label_version": meta.get("spl_version"), "effective_date": meta.get("effective_date"), "source_url": dailymed.get("source_url")}
        for section in dailymed["sections"]:
            if not isinstance(section, dict) or not isinstance(section.get("text"), str) or not section["text"].strip():
                continue
            heading = _heading(section.get("title"))
            for domain, headings in _DAILYMED_HEADINGS.items():
                if heading in headings:
                    records.append(_record(domain, "DailyMed", section.get("title"), section["text"].strip(), dict(prov), {"product_title": dailymed.get("selected_title")}))
                    break
    fda = openfda_result if isinstance(openfda_result, dict) else {}
    if fda.get("status") == "success" and isinstance(fda.get("labels"), list):
        for label in fda["labels"]:
            if not isinstance(label, dict):
                continue
            prov = {"label_set_id": _first(label.get("set_id") or label.get("spl_set_id")), "label_id": _first(label.get("id")), "label_version": _first(label.get("version")), "effective_date": _first(label.get("effective_time")), "application_number": _first(label.get("application_number"))}
            scope = {"generic_name": _first(label.get("generic_name")), "brand_name": _first(label.get("brand_name")), "manufacturer": _first(label.get("manufacturer_name")), "route": _first(label.get("route")), "product_ndc": _first(label.get("product_ndc")), "product_type": _first(label.get("product_type"))}
            for domain, fields in _OPENFDA_FIELDS.items():
                seen = set()
                for field in fields:
                    for text in _texts(label.get(field)):
                        if text not in seen:
                            records.append(_record(domain, "openFDA", field, text, dict(prov), dict(scope)))
                            seen.add(text)
    dedup, seen = [], set()
    for item in records:
        key = (item["source"], item["domain"], item["text"], item["provenance"].get("label_set_id"), item["provenance"].get("label_id"))
        if key not in seen:
            seen.add(key); dedup.append(item)
    by_domain = {}
    for domain in _DAILYMED_HEADINGS:
        group = [r for r in dedup if r["domain"] == domain]
        by_domain[domain] = {"status": "available" if group else "not_found_in_retrieved_labels", "record_count": len(group), "sources": sorted({r["source"] for r in group})}
    return {
        "schema_version": "1.0", "status": "available" if dedup else ("retrieval_incomplete" if any(x.get("status") == "error" for x in (dailymed, fda)) else "not_assessed"),
        "records": dedup, "record_count": len(dedup), "coverage_by_domain": by_domain,
        "source_status": {"DailyMed": dailymed.get("status", "not_assessed"), "openFDA": fda.get("status", "not_assessed")},
        "interpretation_policy": {"source_text_preserved": True, "numeric_tokens_are_not_independently_interpreted": True, "product_route_formulation_strength_and_indication_scope_required": True, "no_patient_specific_regimen_is_calculated": True, "missing_evidence_is_not_a_zero_dose_or_safety_finding": True},
    }


def assess_patient_dosing_context(medicine_profile, patient_context):
    """Surface relevant dosing-label candidates; never compute a regimen."""
    from engine.patient_context_intelligence import _validate_context
    context = _validate_context(patient_context)
    safety = medicine_profile.get("safety") if isinstance(medicine_profile, dict) else {}
    dosing = safety.get("clinical_dosing_intelligence") if isinstance(safety, dict) else {}
    records = dosing.get("records", []) if isinstance(dosing, dict) else []
    age = context.get("age_years")
    requested = []
    if age is not None:
        requested.append("pediatric_dosing" if age < 18 else "geriatric_dosing" if age >= 65 else "dosage_and_administration")
    if context.get("renal_function", {}).get("impairment_status") not in (None, "normal", "unknown"):
        requested.append("renal_dosing")
    if context.get("hepatic_function", {}).get("impairment_status") not in (None, "normal", "unknown"):
        requested.append("hepatic_dosing")
    if context.get("pregnancy_status") == "pregnant": requested.append("pregnancy_dosing")
    if context.get("lactation_status") == "breastfeeding": requested.append("lactation_dosing")
    matched = [r for r in records if r.get("domain") in requested]
    for item in matched:
        item = item  # source objects are not mutated
    sources = {r.get("source") for r in matched}
    conflicts = []
    for domain in requested:
        group = [r for r in matched if r.get("domain") == domain]
        if len(group) > 1:
            restrictive = [r for r in group if re.search(r"\b(contraindicated|do not use|must not|avoid)\b", r.get("text", ""), re.I)]
            permissive = [r for r in group if re.search(r"\b(recommended|may be used|can be administered|use)\b", r.get("text", ""), re.I)]
            if restrictive and permissive:
                conflicts.append({"domain": domain, "status": "potentially_conflicting_language_requires_review", "evidence_ids": [r.get("evidence_id") for r in restrictive + permissive]})
    provenance_complete = all(r.get("provenance", {}).get("label_set_id") or r.get("provenance", {}).get("label_id") for r in matched)
    distinct_statements = {re.sub(r"\s+", " ", r.get("text", "")).strip().casefold() for r in matched}
    # Matching text across DailyMed/openFDA can be the same underlying label;
    # source count alone must not be treated as independent corroboration.
    confidence = "moderate" if matched and len(sources) > 1 and len(distinct_statements) > 1 and provenance_complete else "limited" if matched else "insufficient"
    return {
        "schema_version": "1.0", "status": "evidence_candidates_found" if matched else "no_matching_dosing_evidence_found",
        "requested_domains": list(dict.fromkeys(requested)), "matched_evidence": matched, "matched_evidence_count": len(matched),
        "evidence_support": {"grade": confidence, "basis": {"source_count": len(sources), "provenance_complete": provenance_complete, "record_count": len(matched), "distinct_statement_count": len(distinct_statements)}, "not_a_probability_or_clinical_risk_score": True},
        "conflict_assessment": {"status": "review_required" if conflicts else "no_automated_conflict_detected", "conflicts": conflicts, "absence_of_detected_conflict_is_not_proof_of_consistency": True},
        "regimen": None, "regimen_status": "not_calculated",
        "interpretation_policy": {"no_dose_or_frequency_is_generated": True, "dose_tokens_are_source_anchors_only": True, "label_scope_must_be_verified": True, "clinician_review_required": True},
    }
