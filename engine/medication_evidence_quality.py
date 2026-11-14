"""Evidence/data-quality review for supplied medication records; no clinical inference."""
from __future__ import annotations
import hashlib, json
from engine.medication_reconciliation import reconcile_medications, MedicationReconciliationError

class MedicationEvidenceQualityError(ValueError): pass

_ALLOWED_EVIDENCE = {"evidence_id", "source", "source_type", "record_date", "status", "scope", "text", "domain"}

def assess_medication_evidence_quality(medications, evidence_records, as_of_date=None):
    base = reconcile_medications(medications, as_of_date=as_of_date)
    if not isinstance(evidence_records, list) or len(evidence_records) > 500:
        raise MedicationEvidenceQualityError("evidence_records must be a list containing at most 500 records.")
    index = {}
    for i, rec in enumerate(evidence_records):
        if not isinstance(rec, dict) or set(rec) - _ALLOWED_EVIDENCE:
            raise MedicationEvidenceQualityError(f"evidence_records[{i}] contains unsupported fields.")
        eid = rec.get("evidence_id")
        if not isinstance(eid, str) or not eid.strip():
            raise MedicationEvidenceQualityError(f"evidence_records[{i}].evidence_id is required.")
        if eid in index: raise MedicationEvidenceQualityError("evidence_id values must be unique.")
        index[eid] = rec
    findings=[]; linked=set()
    for med in medications:
        ids=med.get("evidence_ids") or []
        if not ids:
            findings.append({"code":"MEDICATION_WITHOUT_LINKED_EVIDENCE","severity":"review_required","medication_id":med.get("medication_id")})
        for eid in ids:
            linked.add(eid); rec=index.get(eid)
            if rec is None:
                findings.append({"code":"REFERENCED_EVIDENCE_NOT_SUPPLIED","severity":"review_required","medication_id":med.get("medication_id"),"evidence_id":eid}); continue
            if not rec.get("source") or not rec.get("source_type"):
                findings.append({"code":"EVIDENCE_SOURCE_METADATA_INCOMPLETE","severity":"review_required","medication_id":med.get("medication_id"),"evidence_id":eid})
            if rec.get("status") in {"withdrawn","superseded","retracted","historical"}:
                findings.append({"code":"EVIDENCE_STATUS_REQUIRES_REVIEW","severity":"review_required","medication_id":med.get("medication_id"),"evidence_id":eid,"evidence_status":rec.get("status")})
            if not rec.get("scope"):
                findings.append({"code":"EVIDENCE_SCOPE_NOT_DECLARED","severity":"review_required","medication_id":med.get("medication_id"),"evidence_id":eid})
    for eid in sorted(set(index)-linked):
        findings.append({"code":"UNLINKED_EVIDENCE_RECORD","severity":"information","evidence_id":eid})
    payload={"status":"review_required" if any(x['severity']=='review_required' for x in findings) else "no_structured_evidence_quality_issue_detected","medication_count":len(medications),"evidence_record_count":len(index),"findings":findings,"finding_count":len(findings),"source_reconciliation_fingerprint":base['reconciliation_fingerprint'],"persistence":"not_persisted","limitations":["Metadata checks do not verify source authenticity, content accuracy, clinical relevance or current regulatory validity.","A supplied evidence record is not automatically applicable to a medicine or patient.","Missing evidence is not evidence of absence or safety."]}
    payload['assessment_fingerprint']=hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
    return payload
