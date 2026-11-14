"""Patient-context-aware clinical evidence matching.

This module performs conservative, on-demand matching between a supplied
patient context and already retrieved medicine-label evidence. It does not
diagnose, calculate dose adjustments, estimate patient risk, or replace
clinical judgment. Patient context is processed in memory and is not persisted.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any


_SCHEMA_VERSION = "1.0"
_ALLOWED_CONTEXT_KEYS = {
    "age_years",
    "pregnancy_status",
    "pregnancy_trimester",
    "lactation_status",
    "renal_function",
    "hepatic_function",
    "comorbidities",
}
_FORBIDDEN_IDENTITY_KEYS = {
    "patient_id", "name", "full_name", "date_of_birth", "dob", "mrn",
    "email", "phone", "address", "national_id",
}
_PREGNANCY_STATUSES = {"pregnant", "not_pregnant", "unknown"}
_LACTATION_STATUSES = {"breastfeeding", "not_breastfeeding", "unknown"}
_IMPAIRMENT_STATUSES = {"normal", "mild", "moderate", "severe", "end_stage", "unknown"}


class PatientContextValidationError(ValueError):
    """Raised when a patient-context payload violates the documented schema."""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_number(value: Any, field: str, minimum: float, maximum: float) -> float:
    if not _is_number(value):
        raise PatientContextValidationError(f"{field} must be a number.")
    numeric = float(value)
    if numeric < minimum or numeric > maximum:
        raise PatientContextValidationError(
            f"{field} must be between {minimum:g} and {maximum:g}."
        )
    return numeric


def _validate_context(patient_context: Any) -> dict:
    if not isinstance(patient_context, dict):
        raise PatientContextValidationError("patient_context must be a JSON object.")

    forbidden = sorted(_FORBIDDEN_IDENTITY_KEYS.intersection(patient_context))
    if forbidden:
        raise PatientContextValidationError(
            "Patient identifiers are not accepted by this endpoint."
        )

    unknown = sorted(set(patient_context) - _ALLOWED_CONTEXT_KEYS)
    if unknown:
        raise PatientContextValidationError(
            "Unsupported patient_context field(s): " + ", ".join(unknown)
        )

    context: dict[str, Any] = {}

    if "age_years" in patient_context and patient_context["age_years"] is not None:
        context["age_years"] = _validate_number(
            patient_context["age_years"], "age_years", 0, 120
        )

    pregnancy_status = patient_context.get("pregnancy_status", "unknown")
    if not isinstance(pregnancy_status, str) or pregnancy_status not in _PREGNANCY_STATUSES:
        raise PatientContextValidationError(
            "pregnancy_status must be pregnant, not_pregnant, or unknown."
        )
    if "pregnancy_status" in patient_context:
        context["pregnancy_status"] = pregnancy_status

    trimester = patient_context.get("pregnancy_trimester")
    if trimester is not None:
        if isinstance(trimester, bool) or trimester not in (1, 2, 3):
            raise PatientContextValidationError(
                "pregnancy_trimester must be 1, 2, 3, or null."
            )
        if pregnancy_status != "pregnant":
            raise PatientContextValidationError(
                "pregnancy_trimester can only be supplied when pregnancy_status is pregnant."
            )
        context["pregnancy_trimester"] = int(trimester)

    lactation_status = patient_context.get("lactation_status", "unknown")
    if not isinstance(lactation_status, str) or lactation_status not in _LACTATION_STATUSES:
        raise PatientContextValidationError(
            "lactation_status must be breastfeeding, not_breastfeeding, or unknown."
        )
    if "lactation_status" in patient_context:
        context["lactation_status"] = lactation_status

    for key in ("renal_function", "hepatic_function"):
        value = patient_context.get(key)
        if value is None:
            continue
        if not isinstance(value, dict):
            raise PatientContextValidationError(f"{key} must be a JSON object.")
        allowed = (
            {"impairment_status", "egfr_ml_min_1_73m2",
             "creatinine_clearance_ml_min", "assessment_date"}
            if key == "renal_function"
            else {"impairment_status", "child_pugh_class", "assessment_date"}
        )
        unknown_nested = sorted(set(value) - allowed)
        if unknown_nested:
            raise PatientContextValidationError(
                f"Unsupported {key} field(s): " + ", ".join(unknown_nested)
            )
        normalized = {}
        impairment_status = value.get("impairment_status", "unknown")
        if not isinstance(impairment_status, str) or impairment_status not in _IMPAIRMENT_STATUSES:
            raise PatientContextValidationError(
                f"{key}.impairment_status has an unsupported value."
            )
        normalized["impairment_status"] = impairment_status
        if key == "renal_function":
            for field in ("egfr_ml_min_1_73m2", "creatinine_clearance_ml_min"):
                if value.get(field) is not None:
                    normalized[field] = _validate_number(
                        value[field], f"{key}.{field}", 0, 250
                    )
        else:
            child_pugh = value.get("child_pugh_class")
            if child_pugh is not None:
                if not isinstance(child_pugh, str) or child_pugh not in {"A", "B", "C"}:
                    raise PatientContextValidationError(
                        "hepatic_function.child_pugh_class must be A, B, or C."
                    )
                normalized["child_pugh_class"] = child_pugh
        assessment_date = value.get("assessment_date")
        if assessment_date is not None:
            if not isinstance(assessment_date, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}", assessment_date
            ):
                raise PatientContextValidationError(
                    f"{key}.assessment_date must use YYYY-MM-DD."
                )
            normalized["assessment_date"] = assessment_date
        context[key] = normalized

    comorbidities = patient_context.get("comorbidities", [])
    if not isinstance(comorbidities, list):
        raise PatientContextValidationError("comorbidities must be a list of strings.")
    if len(comorbidities) > 30:
        raise PatientContextValidationError("comorbidities may contain at most 30 items.")
    normalized_conditions = []
    for item in comorbidities:
        if not isinstance(item, str) or not item.strip() or len(item.strip()) > 100:
            raise PatientContextValidationError(
                "Each comorbidity must be a non-empty string of at most 100 characters."
            )
        clean = re.sub(r"\s+", " ", item.strip())
        if clean not in normalized_conditions:
            normalized_conditions.append(clean)
    if "comorbidities" in patient_context:
        context["comorbidities"] = normalized_conditions
    return context


def _normalize_phrase(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _phrase_present(phrase: str, text: str) -> bool:
    normalized_phrase = _normalize_phrase(phrase)
    normalized_text = _normalize_phrase(text)
    if not normalized_phrase or not normalized_text:
        return False
    return f" {normalized_phrase} " in f" {normalized_text} "


def _stable_evidence_id(record: dict) -> str:
    identity = {
        "source": record.get("source"),
        "domain": record.get("domain"),
        "section": record.get("section"),
        "text": record.get("text"),
        "provenance": record.get("provenance") or {},
        "scope": record.get("scope") or {},
    }
    encoded = json.dumps(identity, sort_keys=True, ensure_ascii=False, default=str)
    return "safety-" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


def _legacy_population_records(profile: dict, domains: set[str]) -> list[dict]:
    special = profile.get("special_populations")
    if not isinstance(special, dict):
        return []
    records = []
    for domain in domains:
        value = special.get(domain)
        if value is None or value == "" or value == [] or value == {}:
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            if isinstance(item, str):
                text = item.strip()
            elif isinstance(item, dict):
                text = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
            else:
                text = str(item).strip()
            if text:
                records.append({
                    "domain": domain,
                    "source": "legacy_profile_field",
                    "section": f"special_populations.{domain}",
                    "text": text,
                    "provenance": {"status": "not_attached_to_legacy_field"},
                    "scope": {},
                    "evidence_origin": "legacy_profile_field",
                })
    return records


def _context_factors(context: dict) -> tuple[list[dict], dict]:
    factors: list[dict] = []
    summary = {
        "age_group": "not_provided",
        "pregnancy_context": context.get("pregnancy_status", "unknown"),
        "pregnancy_trimester": context.get("pregnancy_trimester"),
        "lactation_context": context.get("lactation_status", "unknown"),
        "renal_function_provided": "renal_function" in context,
        "hepatic_function_provided": "hepatic_function" in context,
        "comorbidity_count": len(context.get("comorbidities", [])),
    }

    age = context.get("age_years")
    if age is not None:
        if age < 18:
            summary["age_group"] = "pediatric"
            factors.append({
                "factor": "age",
                "value_label": "pediatric_age_context",
                "domains": {"pediatric"},
                "match_reason": "Age supplied is below 18 years; pediatric label evidence is surfaced for review.",
            })
        elif age >= 65:
            summary["age_group"] = "geriatric"
            factors.append({
                "factor": "age",
                "value_label": "geriatric_age_context",
                "domains": {"geriatric"},
                "match_reason": "Age supplied is 65 years or older; geriatric label evidence is surfaced for review.",
            })
        else:
            summary["age_group"] = "adult"

    if context.get("pregnancy_status") == "pregnant":
        factors.append({
            "factor": "pregnancy",
            "value_label": "pregnant",
            "domains": {"pregnancy", "pregnancy_lactation_combined", "special_populations_general"},
            "match_reason": "Pregnancy-related label evidence is surfaced because pregnancy was reported.",
        })
    if context.get("lactation_status") == "breastfeeding":
        factors.append({
            "factor": "lactation",
            "value_label": "breastfeeding",
            "domains": {"lactation", "pregnancy_lactation_combined", "special_populations_general"},
            "match_reason": "Lactation-related label evidence is surfaced because breastfeeding was reported.",
        })

    renal = context.get("renal_function")
    if isinstance(renal, dict):
        renal_status = renal.get("impairment_status", "unknown")
        has_measurement = any(
            renal.get(field) is not None
            for field in ("egfr_ml_min_1_73m2", "creatinine_clearance_ml_min")
        )
        if renal_status not in {"normal", "unknown"} or has_measurement:
            factors.append({
                "factor": "renal_function",
                "value_label": "renal_function_context",
                "domains": {"renal", "special_populations_general"},
                "match_reason": "Renal-function context was supplied; renal label evidence is surfaced without calculating a dose.",
            })

    hepatic = context.get("hepatic_function")
    if isinstance(hepatic, dict):
        hepatic_status = hepatic.get("impairment_status", "unknown")
        if hepatic_status not in {"normal", "unknown"} or hepatic.get("child_pugh_class"):
            factors.append({
                "factor": "hepatic_function",
                "value_label": "hepatic_function_context",
                "domains": {"hepatic", "special_populations_general"},
                "match_reason": "Hepatic-function context was supplied; hepatic label evidence is surfaced without calculating a dose.",
            })

    for condition in context.get("comorbidities", []):
        factors.append({
            "factor": "comorbidity",
            "value_label": condition,
            "domains": set(),
            "match_reason": "A source statement contains the supplied comorbidity phrase; this is a lexical candidate, not a validated clinical association.",
        })
    return factors, summary



def _unwrap_ddi_record(record: dict) -> dict:
    nested = record.get("evidence")
    return nested if isinstance(nested, dict) else record


def _collect_pair_ddi_records(ddi_assessment: Any) -> tuple[list[dict], str]:
    """Collect only DDI evidence from an explicitly structurally verified pair."""
    if not isinstance(ddi_assessment, dict):
        return [], "not_supplied"

    reconciliation = ddi_assessment.get("clinical_evidence_reconciliation")
    reconciliation = reconciliation if isinstance(reconciliation, dict) else {}
    identity_resolution = ddi_assessment.get("identity_resolution")
    if not isinstance(identity_resolution, dict):
        identity_resolution = ddi_assessment.get("identity_assessments")
    identity_roles = (
        identity_resolution.get("perpetrator"),
        identity_resolution.get("affected"),
    ) if isinstance(identity_resolution, dict) else (None, None)
    structurally_matched_roles = all(
        isinstance(role, dict)
        and role.get("ddi_identity_eligible") is True
        and isinstance(role.get("molecular_identity"), dict)
        and role["molecular_identity"].get("status") == "matched"
        for role in identity_roles
    )
    verified = (
        ddi_assessment.get("structural_identity_verified") is True
        and reconciliation.get("identity_status") == "matched"
        and structurally_matched_roles
    )
    if not verified:
        return [], "blocked_by_identity_gate"

    normalized_records = reconciliation.get("records")
    if not isinstance(normalized_records, list):
        normalized_records = []

    collected = []
    for normalized in normalized_records:
        if not isinstance(normalized, dict):
            continue
        original = normalized.get("original_record")
        original = original if isinstance(original, dict) else {}
        evidence = _unwrap_ddi_record(original)
        statement = normalized.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            for field in ("original_statement", "recommendation", "statement", "text"):
                candidate = evidence.get(field)
                if isinstance(candidate, str) and candidate.strip():
                    statement = candidate.strip()
                    break
        if not isinstance(statement, str) or not statement.strip():
            continue
        scope = normalized.get("scope")
        scope = scope if isinstance(scope, dict) else {}
        provenance = evidence.get("source_provenance")
        provenance = provenance if isinstance(provenance, dict) else {}
        collected.append({
            "domain": "drug_drug_interaction",
            "source": normalized.get("source") or provenance.get("source") or "unknown",
            "section": evidence.get("section") or scope.get("section") or "Drug Interactions",
            "text": statement.strip(),
            "provenance": {
                "source": normalized.get("source") or provenance.get("source"),
                "source_locator": normalized.get("source_locator") or provenance.get("set_id"),
                "effective_date": normalized.get("effective_date") or provenance.get("effective_time"),
                "label_version": normalized.get("version") or provenance.get("version"),
            },
            "scope": scope,
            "evidence_origin": "pair_specific_ddi_reconciliation",
            "semantic_kind": normalized.get("semantic_kind"),
        })
    return collected, "verified_pair_evidence_available" if collected else "verified_pair_no_records"


def _ddi_factor_matches(factor: dict, record: dict) -> bool:
    text = record.get("text") if isinstance(record.get("text"), str) else ""
    scope = record.get("scope") if isinstance(record.get("scope"), dict) else {}
    searchable = " ".join(
        [text] + [
            str(scope.get(key) or "")
            for key in ("population", "indication", "dose_context", "route", "formulation")
        ]
    )
    kind = factor.get("factor")
    if kind == "comorbidity":
        return _phrase_present(factor.get("value_label", ""), searchable)

    variants = {
        "age": (
            ("pediatric", "paediatric", "children", "child", "adolescent", "infant", "neonate")
            if factor.get("value_label") == "pediatric_age_context"
            else ("geriatric", "elderly", "older adult", "older patient", "aged")
        ),
        "pregnancy": ("pregnan", "gestation", "maternal", "fetal", "foetal"),
        "lactation": ("lactat", "breastfeed", "breast feeding", "nursing mother"),
        "renal_function": ("renal", "kidney impairment", "creatinine clearance", "egfr"),
        "hepatic_function": ("hepatic", "liver impairment", "child pugh", "child-pugh"),
    }
    for phrase in variants.get(kind, ()):
        if phrase.endswith("n") and phrase in {"pregnan", "lactat"}:
            if phrase in _normalize_phrase(searchable):
                return True
        elif _phrase_present(phrase, searchable):
            return True
    return False


def _match_pair_ddi_context(factors: list[dict], ddi_records: list[dict]) -> list[dict]:
    matched = {}
    for factor in factors:
        for record in ddi_records:
            if not _ddi_factor_matches(factor, record):
                continue
            evidence_id = _stable_evidence_id(record)
            item = matched.get(evidence_id)
            if item is None:
                item = {
                    "evidence_id": evidence_id,
                    "domain": "drug_drug_interaction",
                    "source": record.get("source", "unknown"),
                    "section": record.get("section"),
                    "text": record.get("text"),
                    "provenance": record.get("provenance", {}),
                    "scope": record.get("scope", {}),
                    "evidence_origin": "pair_specific_ddi_reconciliation",
                    "match_type": "ddi_context_candidate",
                    "matched_context_factors": [],
                    "matched_context_values": [],
                    "clinical_relevance_established": False,
                }
                matched[evidence_id] = item
            if factor["factor"] not in item["matched_context_factors"]:
                item["matched_context_factors"].append(factor["factor"])
            if factor["value_label"] not in item["matched_context_values"]:
                item["matched_context_values"].append(factor["value_label"])
    return list(matched.values())

def build_patient_context_intelligence(
    medicine_profile: dict | None,
    patient_context: dict,
    ddi_assessment: dict | None = None,
) -> dict:
    """Match supplied patient context to existing label evidence without risk scoring."""
    context = _validate_context(patient_context)
    profile = medicine_profile if isinstance(medicine_profile, dict) else {}
    safety = profile.get("safety") if isinstance(profile.get("safety"), dict) else {}
    clinical_safety = safety.get("clinical_safety_intelligence")
    if not isinstance(clinical_safety, dict):
        clinical_safety = {}
    source_records = clinical_safety.get("records")
    if not isinstance(source_records, list):
        source_records = []

    factors, summary = _context_factors(context)
    ddi_records, ddi_status = _collect_pair_ddi_records(ddi_assessment)
    matched_ddi_records = _match_pair_ddi_context(factors, ddi_records)
    records = [item for item in source_records if isinstance(item, dict)]
    domain_union = set().union(*(factor["domains"] for factor in factors)) if factors else set()
    records.extend(_legacy_population_records(profile, domain_union))

    matched: dict[str, dict] = {}
    unmatched_factors = []
    for factor in factors:
        factor_matches = []
        for record in records:
            text = record.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            domain = record.get("domain")
            lexical_match = (
                factor["factor"] == "comorbidity"
                and _phrase_present(factor["value_label"], text)
            )
            domain_match = bool(factor["domains"] and domain in factor["domains"])
            if not (domain_match or lexical_match):
                continue
            evidence_id = _stable_evidence_id(record)
            existing = matched.get(evidence_id)
            if existing is None:
                existing = {
                    "evidence_id": evidence_id,
                    "domain": domain or "unclassified",
                    "source": record.get("source", "unknown"),
                    "section": record.get("section"),
                    "text": text,
                    "provenance": record.get("provenance") if isinstance(record.get("provenance"), dict) else {},
                    "scope": record.get("scope") if isinstance(record.get("scope"), dict) else {},
                    "evidence_origin": record.get("evidence_origin", "clinical_safety_intelligence"),
                    "match_type": "domain_context" if domain_match else "lexical_candidate",
                    "matched_context_factors": [],
                    "matched_context_values": [],
                    "clinical_relevance_established": False,
                }
                matched[evidence_id] = existing
            if factor["factor"] not in existing["matched_context_factors"]:
                existing["matched_context_factors"].append(factor["factor"])
            if factor["value_label"] not in existing["matched_context_values"]:
                existing["matched_context_values"].append(factor["value_label"])
            factor_matches.append(evidence_id)
        if not factor_matches:
            unmatched_factors.append({
                "factor": factor["factor"],
                "context": factor["value_label"],
                "status": "no_matching_label_evidence_found",
            })

    matched_records = list(matched.values())
    domain_assessments = {}
    factor_groups = {}
    for factor in factors:
        factor_groups.setdefault(factor["factor"], []).append(factor)
    for key, grouped_factors in factor_groups.items():
        related = [
            item for item in matched_records
            if key in item["matched_context_factors"]
        ]
        domain_assessments[key] = {
            "status": "evidence_candidates_found" if related else "no_matching_label_evidence_found",
            "evidence_count": len(related),
            "contexts": [item["value_label"] for item in grouped_factors],
            "match_reason": grouped_factors[0]["match_reason"],
        }

    if not factors and not context:
        status = "no_context_factors_supplied"
    elif not factors:
        status = "context_supplied_no_specific_label_domain_triggered"
    elif matched_records:
        status = "context_evidence_candidates_found"
    else:
        status = "context_supplied_no_matching_label_evidence"

    return {
        "schema_version": _SCHEMA_VERSION,
        "status": status,
        "context_summary": summary,
        "domain_assessments": domain_assessments,
        "matched_evidence": matched_records,
        "matched_evidence_count": len(matched_records),
        "unmatched_context_factors": unmatched_factors,
        "ddi_context_assessment": {
            "status": ddi_status,
            "matched_evidence": matched_ddi_records,
            "matched_evidence_count": len(matched_ddi_records),
            "interpretation_limit": (
                "Only DDI evidence from a structurally verified drug pair is considered. "
                "Population or condition phrase matches are candidates for review, not patient-specific interaction risk."
            ),
        },
        "interpretation_policy": {
            "on_demand_only": True,
            "patient_context_is_not_persisted": True,
            "no_patient_identifier_is_accepted": True,
            "no_diagnosis_or_risk_score_is_generated": True,
            "no_dose_or_regimen_is_calculated": True,
            "no_severity_or_probability_is_inferred": True,
            "label_text_is_contextual_evidence_not_individualized_advice": True,
            "lexical_comorbidity_matches_are_candidates_only": True,
            "ddi_context_matching_requires_structurally_verified_pair": True,
            "ddi_context_matches_are_candidates_not_patient_specific_risk": True,
            "missing_label_evidence_is_not_evidence_of_safety": True,
            "product_scope_and_label_version_require_review": True,
        },
        "limitations": [
            "This operation matches supplied context to retrieved label statements; it does not diagnose or establish an individualized clinical risk.",
            "Age bands are used only to surface pediatric or geriatric label sections; they do not establish dosing eligibility.",
            "Renal and hepatic values are not converted into dose recommendations or disease stages.",
            "Comorbidity matches are phrase-based candidates and require qualified clinical interpretation.",
            "Product, route, formulation, strength, label version, and indication must be checked before applying a label statement.",
            "No matched statement does not mean the medicine is safe for the supplied context.",
        ],
    }
