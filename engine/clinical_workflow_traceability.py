"""Deterministic, non-persistent workflow envelope for medication review outputs."""
from __future__ import annotations
import hashlib,json
from engine.medication_evidence_quality import assess_medication_evidence_quality
from engine.medication_monitoring import assess_medication_monitoring
from engine.medication_reconciliation import reconcile_medications

class ClinicalWorkflowError(ValueError):pass

def build_clinical_workflow(medications,evidence_records,monitoring_items,as_of_date=None,review_status='pending',reviewer_role=None,decision_notes=None):
    if review_status not in {'pending','in_review','reviewed','escalated'}:raise ClinicalWorkflowError('review_status is unsupported.')
    if reviewer_role is not None and (not isinstance(reviewer_role,str) or len(reviewer_role)>80):raise ClinicalWorkflowError('reviewer_role must be a string of at most 80 characters.')
    if decision_notes is not None and (not isinstance(decision_notes,str) or len(decision_notes)>2000):raise ClinicalWorkflowError('decision_notes must be a string of at most 2000 characters.')
    rec=reconcile_medications(medications,as_of_date=as_of_date)
    quality=assess_medication_evidence_quality(medications,evidence_records,as_of_date=as_of_date)
    monitoring=assess_medication_monitoring(monitoring_items,as_of_date=as_of_date,medication_ids=[m['medication_id'] for m in medications])
    blockers=sum(1 for section in (rec,quality,monitoring) for f in section.get('findings',[]) if f.get('severity')=='review_required')
    workflow={'workflow_type':'medication_review_traceability','review_status':review_status,'reviewer_role':reviewer_role,'decision_notes':decision_notes,'as_of_date':rec['as_of_date'],'sections':{'medication_reconciliation':rec,'evidence_quality':quality,'monitoring_follow_up':monitoring},'review_required_count':blockers,'workflow_outcome':'review_required' if blockers else 'no_structured_review_signal_detected','persistence':'not_persisted','audit_events':[{'event':'assessment_created','status':'not_persisted','assessment_type':'medication_review_traceability'}],'limitations':['Workflow status and notes are supplied workflow metadata, not proof of clinician review or approval.','No medication change, order, prescription or safety clearance is generated.','Assessment covers only supplied records and explicitly linked evidence.']}
    workflow['workflow_fingerprint']=hashlib.sha256(json.dumps(workflow,sort_keys=True,default=str).encode()).hexdigest()
    return workflow
