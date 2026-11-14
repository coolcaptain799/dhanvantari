"""Date-bounded medication history timeline and explicit overlap detection."""
from __future__ import annotations
from datetime import date
from engine.medication_reconciliation import MedicationReconciliationError, _date, reconcile_medications

def build_medication_timeline(medications, window_start, window_end):
    start=_date(window_start,'window_start'); end=_date(window_end,'window_end')
    if end<start: raise MedicationReconciliationError('window_end cannot precede window_start.')
    base=reconcile_medications(medications,as_of_date=end)
    events=[]; overlaps=[]
    rows=[]
    for m in medications:
        ms=_date(m.get('start_date'),'start_date') or start; me=_date(m.get('end_date'),'end_date') or end
        if me<start or ms>end: continue
        rows.append((m, max(ms,start), min(me,end)))
        events.append({'date':max(ms,start),'event':'medication_start' if ms>=start else 'ongoing_at_window_start','medication_id':m['medication_id'],'active_ingredient':m['active_ingredient']})
        if me<=end: events.append({'date':me,'event':'medication_end','medication_id':m['medication_id'],'active_ingredient':m['active_ingredient']})
    for i,(a,as_,ae) in enumerate(rows):
        for b,bs,be in rows[i+1:]:
            if a['active_ingredient'].strip().casefold()==b['active_ingredient'].strip().casefold() and max(as_,bs)<=min(ae,be):
                overlaps.append({'code':'SAME_INGREDIENT_DATE_OVERLAP','severity':'review_required','medication_ids':[a['medication_id'],b['medication_id']],'overlap_start':max(as_,bs),'overlap_end':min(ae,be)})
    events.sort(key=lambda x:(x['date'],x['event'],x['medication_id']))
    return {'status':'review_required' if overlaps else 'timeline_generated_no_same_text_ingredient_overlap_detected','window':{'start':start,'end':end},'events':events,'overlaps':overlaps,'overlap_count':len(overlaps),'source_reconciliation_fingerprint':base['reconciliation_fingerprint'],'persistence':'not_persisted','limitations':['Timeline reflects supplied dates only; missing dates are bounded to the requested window for display, not asserted as known exposure.','Same-ingredient matching is lexical and does not establish pharmacological equivalence.','Overlap is a review signal, not proof of harmful duplicate therapy.']}
