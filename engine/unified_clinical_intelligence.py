"""Step 5.27/5.30: bounded orchestration of evidence, workflow, graph and explainability."""
from __future__ import annotations
import hashlib,json
from engine.clinical_evidence_coverage import assess_evidence_coverage
from engine.explainable_clinical_decision_support import build_explainable_review
from engine.clinical_knowledge_graph import build_clinical_knowledge_graph
from engine.clinical_validation_quality import validate_clinical_assessment
from engine.clinical_workflow_traceability import build_clinical_workflow
class UnifiedClinicalIntelligenceError(ValueError): pass

def assess_unified_clinical_intelligence(medications,evidence_records,monitoring_items,required_domains,as_of_date=None):
    workflow=build_clinical_workflow(medications,evidence_records,monitoring_items,as_of_date=as_of_date)
    coverage=assess_evidence_coverage(required_domains,evidence_records)
    graph=build_clinical_knowledge_graph(medications,evidence_records)
    findings=[]
    for section_name,section in workflow['sections'].items():
        for i,f in enumerate(section.get('findings',[])):
            findings.append({'finding_id':f'{section_name}:{i+1}','code':f.get('code','WORKFLOW_SIGNAL'),'severity':f.get('severity','information'),'description':f.get('code','Workflow finding'),'evidence_ids':[f['evidence_id']] if f.get('evidence_id') else [],'source_module':section_name})
    for i,d in enumerate(coverage['missing_domains']): findings.append({'finding_id':f'coverage:{i+1}','code':'EVIDENCE_DOMAIN_GAP','severity':'review_required','description':f'Missing current metadata coverage for domain: {d}','evidence_ids':[],'source_module':'evidence_coverage'})
    explain=build_explainable_review(findings)
    result={'assessment_type':'unified_clinical_intelligence','workflow':workflow,'evidence_coverage':coverage,'knowledge_graph':graph,'explainable_review':explain,'persistence':'not_persisted','limitations':['This is a structured orchestration of supplied records, not an autonomous clinical decision or prescription.','All findings require qualified human review; absence of findings is not proof of safety.']}
    result['assessment_fingerprint']=hashlib.sha256(json.dumps(result,sort_keys=True,default=str).encode()).hexdigest()
    result['validation']=validate_clinical_assessment(result)
    return result
