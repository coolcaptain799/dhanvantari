"""Step 5.29: cross-module structural validation and deterministic QA summary."""
from __future__ import annotations
import hashlib,json
class ClinicalValidationError(ValueError): pass

def validate_clinical_assessment(assessment):
    if not isinstance(assessment,dict): raise ClinicalValidationError('assessment must be an object.')
    checks=[]
    for key in ('assessment_type','persistence'):
        checks.append({'check':key+'_present','passed':bool(assessment.get(key))})
    fp=assessment.get('assessment_fingerprint') or assessment.get('workflow_fingerprint') or assessment.get('coverage_fingerprint') or assessment.get('explanation_fingerprint')
    checks.append({'check':'deterministic_fingerprint_present','passed':isinstance(fp,str) and len(fp)>=32})
    findings=assessment.get('findings',[])
    checks.append({'check':'findings_shape','passed':isinstance(findings,list)})
    failed=[x['check'] for x in checks if not x['passed']]
    result={'validation_type':'clinical_assessment_structural_qa','status':'passed' if not failed else 'review_required','checks':checks,'failed_checks':failed,'persistence':'not_persisted','limitations':['Structural validation is not clinical validation, regulatory validation, security certification or production readiness.']}
    result['validation_fingerprint']=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest(); return result
