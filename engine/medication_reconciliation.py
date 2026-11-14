"""Medication-list reconciliation with conservative duplicate/overlap signals.
No patient identifiers, persistence, diagnosis, or treatment recommendations."""
from __future__ import annotations
import hashlib, json, re
from datetime import date

class MedicationReconciliationError(ValueError): pass
_ALLOWED = {"medication_id","active_ingredient","brand_name","strength","dose","dose_unit","route","dosage_form","frequency","status","start_date","end_date","source","evidence_ids"}
_STATUSES={"active","stopped","on_hold","unknown"}
def _date(v, field):
    if v is None: return None
    if not isinstance(v,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v): raise MedicationReconciliationError(f"{field} must use YYYY-MM-DD.")
    try: date.fromisoformat(v)
    except ValueError: raise MedicationReconciliationError(f"{field} is not a valid calendar date.")
    return v

def reconcile_medications(medications, as_of_date=None):
    if not isinstance(medications,list) or not 1<=len(medications)<=100: raise MedicationReconciliationError("medications must contain 1–100 entries.")
    as_of_date=_date(as_of_date or date.today().isoformat(),"as_of_date")
    rows=[]
    for i,m in enumerate(medications):
        if not isinstance(m,dict) or set(m)-_ALLOWED: raise MedicationReconciliationError(f"medications[{i}] has unsupported fields.")
        for k in ("medication_id","active_ingredient","route","dosage_form","status"):
            if not isinstance(m.get(k),str) or not m[k].strip() or len(m[k])>160: raise MedicationReconciliationError(f"medications[{i}].{k} is required.")
        status=m['status'].casefold()
        if status not in _STATUSES: raise MedicationReconciliationError(f"medications[{i}].status is unsupported.")
        start=_date(m.get('start_date'),f"medications[{i}].start_date"); end=_date(m.get('end_date'),f"medications[{i}].end_date")
        if start and end and end<start: raise MedicationReconciliationError("end_date cannot precede start_date.")
        if m.get('evidence_ids') is not None and (not isinstance(m['evidence_ids'],list) or any(not isinstance(x,str) or not x.strip() for x in m['evidence_ids'])): raise MedicationReconciliationError("evidence_ids must be a list of non-empty strings.")
        r=dict(m); r['active_ingredient']=m['active_ingredient'].strip().casefold(); r['route']=m['route'].strip().casefold(); r['dosage_form']=m['dosage_form'].strip().casefold(); r['status']=status; r['start_date']=start; r['end_date']=end
        rows.append(r)
    findings=[]
    by={}
    for r in rows:
        if r['status']=='active': by.setdefault(r['active_ingredient'],[]).append(r)
    for ingredient,group in by.items():
        if len(group)>1: findings.append({'code':'DUPLICATE_ACTIVE_INGREDIENT','severity':'review_required','active_ingredient':ingredient,'medication_ids':[x['medication_id'] for x in group],'evidence_ids':sorted({e for x in group for e in x.get('evidence_ids',[])})})
    # Active list entries whose dates do not cover the requested reconciliation date are stale/inconsistent.
    for r in rows:
        if r['status']=='active' and ((r['start_date'] and r['start_date']>as_of_date) or (r['end_date'] and r['end_date']<as_of_date)):
            findings.append({'code':'ACTIVE_STATUS_DATE_MISMATCH','severity':'review_required','medication_id':r['medication_id'],'evidence_ids':list(r.get('evidence_ids',[]))})
    fingerprint=hashlib.sha256(json.dumps({'medications':rows,'as_of_date':as_of_date},sort_keys=True,default=str).encode()).hexdigest()
    return {'status':'review_required' if findings else 'no_structured_duplicate_or_date_conflict_detected','as_of_date':as_of_date,'medication_count':len(rows),'active_count':sum(x['status']=='active' for x in rows),'findings':findings,'finding_count':len(findings),'reconciliation_fingerprint':fingerprint,'persistence':'not_persisted','limitations':['Ingredient matching uses supplied normalized text, not verified molecular identity.','Salt, ester, combination-product and brand equivalence are not inferred.','No adherence, indication appropriateness, interaction or clinical safety conclusion is made.','A clean result does not establish medication-list correctness.']}
