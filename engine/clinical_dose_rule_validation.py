"""Strict validation and transparent arithmetic preview for explicit dose rules.

This module never derives a dosing rule from prose or recommends a regimen.
It only validates a complete, externally reviewed structured rule and computes
its arithmetic preview when all scope and safety gates are satisfied.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

class DoseRuleValidationError(ValueError):
    pass

_ALLOWED_RULE_KEYS = {
    "rule_id", "evidence_ids", "source_verified", "clinician_approved",
    "indication", "route", "dosage_form", "strength", "dose_basis",
    "dose_value", "dose_unit", "frequency_per_day", "max_single_dose",
    "max_daily_dose", "duration_days", "age_min_years", "age_max_years",
    "weight_min_kg", "weight_max_kg", "allowed_renal_statuses",
    "allowed_hepatic_classes", "rule_version", "reviewed_date",
}
_ALLOWED_INPUT_KEYS = {
    "indication", "route", "dosage_form", "age_years", "weight_kg",
    "body_surface_area_m2", "renal_status", "hepatic_class",
}
_NUMERIC_RULE_FIELDS = {
    "dose_value": (0.000001, 1_000_000),
    "frequency_per_day": (0.000001, 24),
    "max_single_dose": (0.000001, 1_000_000),
    "max_daily_dose": (0.000001, 10_000_000),
    "duration_days": (0.000001, 3650),
    "age_min_years": (0, 120), "age_max_years": (0, 120),
    "weight_min_kg": (0.001, 500), "weight_max_kg": (0.001, 500),
}


def _number(value: Any, field: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DoseRuleValidationError(f"{field} must be numeric.")
    result = float(value)
    if not math.isfinite(result) or not low <= result <= high:
        raise DoseRuleValidationError(f"{field} must be between {low:g} and {high:g}.")
    return result


def validate_dose_rule(rule: Any) -> dict:
    if not isinstance(rule, dict):
        raise DoseRuleValidationError("dose_rule must be an object.")
    unknown = sorted(set(rule) - _ALLOWED_RULE_KEYS)
    if unknown:
        raise DoseRuleValidationError("Unsupported dose_rule field(s): " + ", ".join(unknown))
    required = {"rule_id", "evidence_ids", "source_verified", "clinician_approved", "indication", "route", "dosage_form", "dose_basis", "dose_value", "dose_unit", "frequency_per_day", "max_single_dose", "max_daily_dose"}
    missing = sorted(required - set(rule))
    if missing:
        raise DoseRuleValidationError("Missing required dose_rule field(s): " + ", ".join(missing))
    for key in ("rule_id", "indication", "route", "dosage_form"):
        if not isinstance(rule[key], str) or not rule[key].strip() or len(rule[key]) > 160:
            raise DoseRuleValidationError(f"{key} must be a non-empty string of at most 160 characters.")
    evidence = rule["evidence_ids"]
    if not isinstance(evidence, list) or not evidence or len(evidence) > 20 or any(not isinstance(x, str) or not x.strip() for x in evidence):
        raise DoseRuleValidationError("evidence_ids must contain 1–20 non-empty evidence identifiers.")
    if len(set(evidence)) != len(evidence):
        raise DoseRuleValidationError("evidence_ids must be unique.")
    if rule["source_verified"] is not True or rule["clinician_approved"] is not True:
        raise DoseRuleValidationError("Calculation is blocked until source verification and clinician approval are both explicitly true.")
    if rule["dose_basis"] not in {"fixed", "mg_per_kg", "mg_per_m2"}:
        raise DoseRuleValidationError("dose_basis must be fixed, mg_per_kg, or mg_per_m2.")
    if rule["dose_unit"] != "mg":
        raise DoseRuleValidationError("This calculation engine currently supports mg only; no unit conversion is inferred.")
    normalized = dict(rule)
    for field, (low, high) in _NUMERIC_RULE_FIELDS.items():
        if field in rule and rule[field] is not None:
            normalized[field] = _number(rule[field], field, low, high)
    if normalized["max_single_dose"] < normalized["dose_value"] and rule["dose_basis"] == "fixed":
        raise DoseRuleValidationError("max_single_dose cannot be below the fixed dose_value.")
    if normalized["max_daily_dose"] < normalized["max_single_dose"]:
        raise DoseRuleValidationError("max_daily_dose cannot be below max_single_dose.")
    if "age_min_years" in normalized and "age_max_years" in normalized and normalized["age_min_years"] > normalized["age_max_years"]:
        raise DoseRuleValidationError("age_min_years cannot exceed age_max_years.")
    if "weight_min_kg" in normalized and "weight_max_kg" in normalized and normalized["weight_min_kg"] > normalized["weight_max_kg"]:
        raise DoseRuleValidationError("weight_min_kg cannot exceed weight_max_kg.")
    for field, allowed in (("allowed_renal_statuses", {"normal", "mild", "moderate", "severe", "end_stage", "unknown"}), ("allowed_hepatic_classes", {"A", "B", "C", "unknown"})):
        if field in rule:
            values = rule[field]
            if not isinstance(values, list) or not values or any(x not in allowed for x in values):
                raise DoseRuleValidationError(f"{field} must be a non-empty list of supported values.")
    if "reviewed_date" in rule and (not isinstance(rule["reviewed_date"], str) or len(rule["reviewed_date"]) != 10):
        raise DoseRuleValidationError("reviewed_date must use YYYY-MM-DD.")
    return {"status": "valid_structured_rule", "rule": normalized, "rule_fingerprint": hashlib.sha256(json.dumps(normalized, sort_keys=True, default=str).encode()).hexdigest(), "validation_scope": "schema_and_internal_consistency_only", "clinical_validity_independently_established": False}


def calculate_dose_preview(dose_rule: Any, patient_inputs: Any) -> dict:
    validation = validate_dose_rule(dose_rule)
    if not isinstance(patient_inputs, dict):
        raise DoseRuleValidationError("patient_inputs must be an object.")
    unknown = sorted(set(patient_inputs) - _ALLOWED_INPUT_KEYS)
    if unknown:
        raise DoseRuleValidationError("Unsupported patient_inputs field(s): " + ", ".join(unknown))
    rule = validation["rule"]
    missing = sorted({"indication", "route", "dosage_form", "age_years"} - set(patient_inputs))
    if missing:
        raise DoseRuleValidationError("Missing patient_inputs field(s): " + ", ".join(missing))
    for field in ("indication", "route", "dosage_form"):
        if not isinstance(patient_inputs[field], str) or patient_inputs[field].strip().casefold() != rule[field].strip().casefold():
            raise DoseRuleValidationError(f"Patient {field} does not exactly match the approved rule scope.")
    age = _number(patient_inputs["age_years"], "age_years", 0, 120)
    if age < rule.get("age_min_years", 0) or age > rule.get("age_max_years", 120):
        raise DoseRuleValidationError("Age is outside the approved rule bounds.")
    if "weight_min_kg" in rule or "weight_max_kg" in rule:
        if "weight_kg" not in patient_inputs:
            raise DoseRuleValidationError("weight_kg is required by this rule.")
        weight = _number(patient_inputs["weight_kg"], "weight_kg", 0.1, 500)
        if weight < rule.get("weight_min_kg", 0.1) or weight > rule.get("weight_max_kg", 500):
            raise DoseRuleValidationError("Weight is outside the approved rule bounds.")
    else:
        weight = patient_inputs.get("weight_kg")
    renal = patient_inputs.get("renal_status", "unknown")
    hepatic = patient_inputs.get("hepatic_class", "unknown")
    if "allowed_renal_statuses" in rule and renal not in rule["allowed_renal_statuses"]:
        raise DoseRuleValidationError("Renal status is not covered by the approved rule; calculation blocked.")
    if "allowed_hepatic_classes" in rule and hepatic not in rule["allowed_hepatic_classes"]:
        raise DoseRuleValidationError("Hepatic class is not covered by the approved rule; calculation blocked.")
    basis = rule["dose_basis"]
    if basis == "fixed":
        basis_value = 1.0
    elif basis == "mg_per_kg":
        if weight is None: raise DoseRuleValidationError("weight_kg is required for mg_per_kg rules.")
        basis_value = _number(weight, "weight_kg", 0.1, 500)
    else:
        if "body_surface_area_m2" not in patient_inputs: raise DoseRuleValidationError("body_surface_area_m2 is required for mg_per_m2 rules.")
        basis_value = _number(patient_inputs["body_surface_area_m2"], "body_surface_area_m2", 0.1, 4.0)
    raw_single = rule["dose_value"] * basis_value
    if raw_single > rule["max_single_dose"]:
        raise DoseRuleValidationError("Calculated single dose exceeds the rule maximum; calculation blocked rather than capped.")
    daily = raw_single * rule["frequency_per_day"]
    if daily > rule["max_daily_dose"]:
        raise DoseRuleValidationError("Calculated daily amount exceeds the rule maximum; calculation blocked rather than capped.")
    return {
        "status": "calculation_preview_only", "calculation": {"single_dose": round(raw_single, 6), "unit": "mg", "frequency_per_day": rule["frequency_per_day"], "daily_amount": round(daily, 6), "basis": basis, "basis_value": basis_value, "arithmetic": f"{rule['dose_value']} mg × {basis_value} × {rule['frequency_per_day']} per day"},
        "rule_id": rule["rule_id"], "rule_fingerprint": validation["rule_fingerprint"], "evidence_ids": list(rule["evidence_ids"]),
        "scope_match": {"indication": True, "route": True, "dosage_form": True, "age_in_bounds": True, "renal_status": renal, "hepatic_class": hepatic},
        "limitations": ["Arithmetic preview only; not a prescription or treatment recommendation.", "Clinical correctness of the supplied rule is not established by schema validation.", "No renal or hepatic dose adjustment is inferred.", "No dose is automatically capped; exceeding a maximum blocks calculation.", "Product strength, concentration, formulation, indication, jurisdiction and current label must be independently verified."],
        "persistence": "not_persisted", "requires_independent_clinician_review": True,
    }
