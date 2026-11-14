"""Evidence-explicit monitoring follow-up tracker; never invents tests or intervals."""
from __future__ import annotations
import hashlib,json,re
from datetime import date

class MedicationMonitoringError(ValueError): pass
_ALLOWED={"monitoring_id","medication_id","parameter","instruction","evidence_id","due_date","completed_date","status","source"}
_STATUSES={"planned","due","completed","cancelled","unknown"}
def _date(v, field):
    if v is None:return None
    if not isinstance(v,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):raise MedicationMonitoringError(f"{field} must use YYYY-MM-DD.")
    try:date.fromisoformat(v)
    except ValueError:raise MedicationMonitoringError(f"{field} is not a valid calendar date.")
    return v

def assess_medication_monitoring(monitoring_items, as_of_date=None, medication_ids=None):
    if not isinstance(monitoring_items,list) or len(monitoring_items)>300:raise MedicationMonitoringError("monitoring_items must be a list containing at most 300 items.")
    as_of_date=_date(as_of_date or date.today().isoformat(),'as_of_date')
    allowed_ids=set(medication_ids or [])
    rows=[]; findings=[]
    seen=set()
    for i,item in enumerate(monitoring_items):
        if not isinstance(item,dict) or set(item)-_ALLOWED:raise MedicationMonitoringError(f"monitoring_items[{i}] contains unsupported fields.")
        for key in ('monitoring_id','medication_id','parameter','instruction','evidence_id','status'):
            if not isinstance(item.get(key),str) or not item[key].strip():raise MedicationMonitoringError(f"monitoring_items[{i}].{key} is required.")
        if item['monitoring_id'] in seen:raise MedicationMonitoringError('monitoring_id values must be unique.')
        seen.add(item['monitoring_id']); status=item['status'].casefold()
        if status not in _STATUSES:raise MedicationMonitoringError(f"monitoring_items[{i}].status is unsupported.")
        due=_date(item.get('due_date'),f'monitoring_items[{i}].due_date'); done=_date(item.get('completed_date'),f'monitoring_items[{i}].completed_date')
        if done and status!='completed':raise MedicationMonitoringError('completed_date requires status=completed.')
        if status=='completed' and not done:raise MedicationMonitoringError('completed status requires completed_date.')
        if due and done and done<due: findings.append({'code':'MONITORING_COMPLETED_BEFORE_DECLARED_DUE_DATE','severity':'information','monitoring_id':item['monitoring_id']})
        if allowed_ids and item['medication_id'] not in allowed_ids:findings.append({'code':'MONITORING_REFERENCES_UNKNOWN_MEDICATION','severity':'review_required','monitoring_id':item['monitoring_id'],'medication_id':item['medication_id']})
        if status!='completed' and status!='cancelled' and due and due<=as_of_date:findings.append({'code':'MONITORING_ITEM_DUE_OR_OVERDUE','severity':'review_required','monitoring_id':item['monitoring_id'],'due_date':due})
        if not item.get('source'):findings.append({'code':'MONITORING_SOURCE_NOT_DECLARED','severity':'review_required','monitoring_id':item['monitoring_id']})
        rows.append({**item,'status':status,'due_date':due,'completed_date':done})
    result={'status':'review_required' if any(x['severity']=='review_required' for x in findings) else 'no_structured_monitoring_issue_detected','as_of_date':as_of_date,'item_count':len(rows),'items':rows,'findings':findings,'finding_count':len(findings),'persistence':'not_persisted','limitations':['Monitoring instructions, parameters and dates must be supplied from verified clinical sources or clinician-defined plans.','No laboratory test, monitoring interval or follow-up date is inferred or prescribed.','This tracker does not determine whether monitoring is clinically sufficient.']}
    result['assessment_fingerprint']=hashlib.sha256(json.dumps(result,sort_keys=True,default=str).encode()).hexdigest()
    return result
