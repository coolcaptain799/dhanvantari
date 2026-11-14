"""Step 5.25: deterministic coverage audit over supplied clinical evidence."""
from __future__ import annotations
import hashlib, json

class EvidenceCoverageError(ValueError): pass

def assess_evidence_coverage(required_domains, evidence_records):
    if not isinstance(required_domains, list) or len(required_domains)>100 or any(not isinstance(x,str) or not x.strip() or len(x)>120 for x in required_domains):
        raise EvidenceCoverageError('required_domains must be a list of at most 100 non-empty strings.')
    if not isinstance(evidence_records,list) or len(evidence_records)>2000:
        raise EvidenceCoverageError('evidence_records must be a list of at most 2000 records.')
    seen=set(); covered=set(); findings=[]
    for i,r in enumerate(evidence_records):
        if not isinstance(r,dict) or set(r)-{'evidence_id','domain','source','status','scope','record_date','source_type','text'}:
            raise EvidenceCoverageError(f'evidence_records[{i}] has unsupported shape.')
        eid=r.get('evidence_id'); domain=r.get('domain')
        if not isinstance(eid,str) or not eid.strip() or eid in seen: raise EvidenceCoverageError('evidence_id values must be unique non-empty strings.')
        seen.add(eid)
        if not isinstance(domain,str) or not domain.strip(): findings.append({'code':'EVIDENCE_DOMAIN_MISSING','evidence_id':eid}); continue
        if domain in required_domains and r.get('status','current')=='current' and r.get('source') and r.get('scope'): covered.add(domain)
        if r.get('status') in {'withdrawn','superseded','retracted','historical'}: findings.append({'code':'NON_CURRENT_EVIDENCE','evidence_id':eid,'status':r['status']})
        if not r.get('source') or not r.get('scope'): findings.append({'code':'EVIDENCE_METADATA_INCOMPLETE','evidence_id':eid})
    missing=sorted(set(required_domains)-covered)
    result={'required_domains':list(dict.fromkeys(required_domains)),'covered_domains':sorted(covered),'missing_domains':missing,'coverage_ratio':round(len(covered)/len(set(required_domains)),4) if set(required_domains) else 1.0,'evidence_count':len(seen),'findings':findings,'status':'coverage_gaps' if missing or findings else 'coverage_metadata_complete','persistence':'not_persisted','limitations':['Coverage measures supplied metadata only; it does not establish clinical sufficiency, authenticity, correctness or patient applicability.','Missing evidence is not evidence of absence or safety.']}
    result['coverage_fingerprint']=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest(); return result
