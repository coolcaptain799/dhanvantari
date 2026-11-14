"""Conservative, evidence-led regimen consistency and safety guard.

This module detects only explicit structured conflicts/signals. It does not
infer diagnoses, calculate doses, or treat absent evidence as reassuring.
"""
from __future__ import annotations
import hashlib, json
from typing import Any

class RegimenGuardError(ValueError):
    pass

_ALLOWED_ITEM = {"medicine_id", "active_ingredient", "route", "dosage_form", "dose_value", "dose_unit", "frequency_per_day", "dose_rule_fingerprint", "evidence_ids"}
_ALLOWED_EVIDENCE = {"evidence_id", "category", "statement", "applies_to_ingredient", "status", "source", "effective_date", "product_scope"}
_CATEGORIES = {"contraindication", "warning", "duplicate_therapy", "dose_limit", "frequency_limit", "route_restriction"}


def _text(value: Any, field: str, limit: int = 160) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise RegimenGuardError(f"{field} must be a non-empty string of at most {limit} characters.")
    return value.strip()


def assess_regimen(regimen: Any, safety_evidence: Any = None, ddi_assessment: Any = None) -> dict:
    if not isinstance(regimen, list) or not 1 <= len(regimen) <= 30:
        raise RegimenGuardError("regimen must contain 1–30 medicine entries.")
    items=[]
    for i, raw in enumerate(regimen):
        if not isinstance(raw, dict): raise RegimenGuardError(f"regimen[{i}] must be an object.")
        extra=set(raw)-_ALLOWED_ITEM
        if extra: raise RegimenGuardError(f"Unsupported regimen[{i}] field(s): {', '.join(sorted(extra))}")
        item={k:raw[k] for k in raw}
        item["medicine_id"]=_text(item.get("medicine_id"), f"regimen[{i}].medicine_id")
        item["active_ingredient"]=_text(item.get("active_ingredient"), f"regimen[{i}].active_ingredient").casefold()
        item["route"]=_text(item.get("route"), f"regimen[{i}].route").casefold()
        item["dosage_form"]=_text(item.get("dosage_form"), f"regimen[{i}].dosage_form").casefold()
        if "dose_value" in item:
            v=item["dose_value"]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or v <= 0: raise RegimenGuardError(f"regimen[{i}].dose_value must be positive numeric.")
        if "frequency_per_day" in item:
            v=item["frequency_per_day"]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not 0 < v <= 24: raise RegimenGuardError(f"regimen[{i}].frequency_per_day must be between 0 and 24.")
        if "evidence_ids" in item and (not isinstance(item["evidence_ids"],list) or any(not isinstance(x,str) or not x.strip() for x in item["evidence_ids"])):
            raise RegimenGuardError(f"regimen[{i}].evidence_ids must be a list of identifiers.")
        items.append(item)
    findings=[]
    def add(code, severity, message, refs=None):
        findings.append({"code":code,"severity":severity,"message":message,"evidence_ids":list(refs or [])})
    by_ingredient={}
    for item in items: by_ingredient.setdefault(item["active_ingredient"],[]).append(item)
    for ingredient, matches in by_ingredient.items():
        if len(matches)>1:
            add("DUPLICATE_ACTIVE_INGREDIENT", "review_required", f"Multiple regimen entries contain the same active ingredient: {ingredient}.", [x for m in matches for x in m.get("evidence_ids",[])])
    evidence=safety_evidence if safety_evidence is not None else []
    if not isinstance(evidence,list) or len(evidence)>500: raise RegimenGuardError("safety_evidence must be a list of at most 500 records.")
    for i, ev in enumerate(evidence):
        if not isinstance(ev,dict) or set(ev)-_ALLOWED_EVIDENCE: raise RegimenGuardError(f"safety_evidence[{i}] has an invalid shape.")
        missing={"evidence_id","category","statement","applies_to_ingredient","status","source"}-set(ev)
        if missing: raise RegimenGuardError(f"safety_evidence[{i}] missing: {', '.join(sorted(missing))}")
        if ev["category"] not in _CATEGORIES or ev["status"] not in {"active", "historical", "uncertain"}: raise RegimenGuardError(f"safety_evidence[{i}] has unsupported category/status.")
        ingredient=_text(ev["applies_to_ingredient"],f"safety_evidence[{i}].applies_to_ingredient").casefold()
        if ev["status"] != "active": continue
        matched=[x for x in items if x["active_ingredient"]==ingredient]
        if not matched: continue
        severity="high" if ev["category"]=="contraindication" else "review_required"
        add("LABEL_"+ev["category"].upper(), severity, _text(ev["statement"],f"safety_evidence[{i}].statement",1000), [str(ev["evidence_id"])])
    ddi_summary="not_assessed"
    if ddi_assessment is not None:
        if not isinstance(ddi_assessment,dict): raise RegimenGuardError("ddi_assessment must be an object.")
        # Only surface explicit pair-specific clinical evidence/recommendations; never infer from a generic status.
        records=ddi_assessment.get("clinical_ddi_evidence",[])
        recs=ddi_assessment.get("clinical_recommendations",[])
        if isinstance(records,list):
            for rec in records:
                if isinstance(rec,dict) and rec.get("evidence_id") and rec.get("statement"):
                    add("DDI_EVIDENCE_REVIEW", "review_required", str(rec["statement"])[:1000], [str(rec["evidence_id"])])
        if isinstance(recs,list):
            for rec in recs:
                if isinstance(rec,dict) and rec.get("recommendation"):
                    add("DDI_RECOMMENDATION_REVIEW", "review_required", str(rec["recommendation"])[:1000], rec.get("evidence_ids",[]))
        ddi_summary="explicit_records_only"
    # Deterministic deduplication without collapsing distinct evidence references.
    seen=set(); unique=[]
    for f in findings:
        key=(f["code"],f["message"],tuple(sorted(f["evidence_ids"])))
        if key not in seen: seen.add(key); unique.append(f)
    findings=unique
    status="review_required" if findings else "no_structured_conflict_detected"
    fingerprint=hashlib.sha256(json.dumps({"regimen":items,"evidence":evidence,"ddi":ddi_assessment},sort_keys=True,default=str).encode()).hexdigest()
    return {"status":status,"assessment_type":"clinical_regimen_consistency_and_safety_guard","findings":findings,"finding_count":len(findings),"ddi_evidence_mode":ddi_summary,"regimen_fingerprint":fingerprint,"evidence_scope":"explicit_structured_records_only","persistence":"not_persisted","limitations":["No finding does not establish that a regimen is safe.","Only supplied structured evidence is evaluated; no external label retrieval is performed.","No dose is prescribed, modified, capped, or calculated.","Clinical review is required before acting on any finding."]}
