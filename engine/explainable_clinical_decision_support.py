"""Step 5.26: explainable review signals; deliberately not a prescribing engine."""
from __future__ import annotations
import hashlib,json

class DecisionSupportError(ValueError): pass
_ALLOWED={'finding_id','code','severity','description','evidence_ids','source_module','status'}
def build_explainable_review(findings, context=None):
    if not isinstance(findings,list) or len(findings)>2000: raise DecisionSupportError('findings must be a list of at most 2000 records.')
    output=[]; seen=set()
    for i,f in enumerate(findings):
        if not isinstance(f,dict) or set(f)-_ALLOWED: raise DecisionSupportError(f'findings[{i}] has unsupported fields.')
        fid=f.get('finding_id') or f"finding-{i+1}"
        if fid in seen: raise DecisionSupportError('finding identifiers must be unique.')
        seen.add(fid)
        evidence=f.get('evidence_ids') or []
        if not isinstance(evidence,list) or any(not isinstance(x,str) or not x for x in evidence): raise DecisionSupportError('evidence_ids must contain non-empty strings.')
        output.append({'finding_id':fid,'signal':f.get('code','UNSPECIFIED_SIGNAL'),'severity':f.get('severity','unknown'),'explanation':f.get('description','No explanation supplied.'),'evidence_ids':list(dict.fromkeys(evidence)),'source_module':f.get('source_module'),'review_state':'requires_human_review' if f.get('severity') in {'review_required','critical','high'} else 'informational_or_unclassified','status':f.get('status','unverified')})
    result={'assessment_type':'explainable_clinical_review_signals','findings':output,'finding_count':len(output),'evidence_linked_count':sum(bool(x['evidence_ids']) for x in output),'context_supplied':context is not None,'outcome':'human_review_required' if any(x['review_state']=='requires_human_review' for x in output) else 'no_high_priority_structured_signal','persistence':'not_persisted','limitations':['Signals explain supplied findings; they do not independently validate their clinical truth.','No diagnosis, treatment recommendation, medication change, prescription or safety clearance is generated.']}
    result['explanation_fingerprint']=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest(); return result
