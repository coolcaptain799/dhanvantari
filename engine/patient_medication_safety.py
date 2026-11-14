"""Unified, non-prescriptive orchestration of supplied patient/medication evidence."""
from __future__ import annotations
import hashlib,json
from engine.medication_reconciliation import reconcile_medications, MedicationReconciliationError
from engine.medication_timeline import build_medication_timeline
from engine.clinical_regimen_safety_guard import assess_regimen

class PatientMedicationSafetyError(ValueError): pass

def assess_patient_medication_safety(medications, safety_evidence=None, ddi_assessment=None, patient_context_summary=None, as_of_date=None, history_window=None):
    reconciliation=reconcile_medications(medications,as_of_date=as_of_date)
    active=[m for m in medications if m.get('status','').casefold()=='active']
    regimen=[]
    for m in active:
        regimen.append({'medicine_id':m['medication_id'],'active_ingredient':m['active_ingredient'],'route':m['route'],'dosage_form':m['dosage_form'],'evidence_ids':m.get('evidence_ids',[])})
    guard=assess_regimen(regimen,safety_evidence=safety_evidence or [],ddi_assessment=ddi_assessment)
    timeline=None
    if history_window is not None:
        if not isinstance(history_window,dict) or set(history_window)!={'start','end'}: raise PatientMedicationSafetyError('history_window must contain exactly start and end.')
        timeline=build_medication_timeline(medications,history_window['start'],history_window['end'])
    context_status='not_supplied'
    if patient_context_summary is not None:
        if not isinstance(patient_context_summary,dict) or set(patient_context_summary)-{'status','finding_count','evidence_ids','assessment_type'}: raise PatientMedicationSafetyError('patient_context_summary contains unsupported fields; pass a de-identified summary only.')
        context_status='summary_supplied_not_recomputed'
    review_count=reconciliation['finding_count']+guard['finding_count']+(timeline['overlap_count'] if timeline else 0)
    payload={'reconciliation':reconciliation,'regimen_safety':guard,'timeline':timeline,'patient_context_status':context_status,'review_signal_count':review_count}
    payload['assessment_fingerprint']=hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
    payload.update({'status':'review_required' if review_count else 'no_structured_review_signal_detected','assessment_type':'unified_patient_medication_safety','persistence':'not_persisted','limitations':['This is not a diagnosis, medication order, prescription, or patient-specific safety clearance.','Only supplied de-identified records and structured evidence are evaluated.','No DDI pair computation or patient-context re-analysis is performed by this orchestrator.','Clinical review is required before changing or stopping medication.']})
    return payload
