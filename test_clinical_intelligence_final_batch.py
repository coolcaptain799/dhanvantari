import unittest
from engine.clinical_evidence_coverage import assess_evidence_coverage, EvidenceCoverageError
from engine.explainable_clinical_decision_support import build_explainable_review, DecisionSupportError
from engine.clinical_knowledge_graph import build_clinical_knowledge_graph
from engine.clinical_validation_quality import validate_clinical_assessment
from engine.unified_clinical_intelligence import assess_unified_clinical_intelligence

class TestFinalBatch(unittest.TestCase):
    def setUp(self):
        self.meds=[{'medication_id':'m1','active_ingredient':'example','route':'oral','dosage_form':'tablet','status':'active','evidence_ids':['e1']}]
        self.evidence=[{'evidence_id':'e1','domain':'label','source':'DailyMed','source_type':'label','scope':'ingredient','status':'current'}]
        self.monitor=[]
    def test_coverage_complete(self):
        r=assess_evidence_coverage(['label'],self.evidence); self.assertEqual(r['coverage_ratio'],1.0)
    def test_coverage_gap(self):
        r=assess_evidence_coverage(['label','monitoring'],self.evidence); self.assertEqual(r['missing_domains'],['monitoring'])
    def test_coverage_invalid(self):
        with self.assertRaises(EvidenceCoverageError): assess_evidence_coverage(['label'],[{'evidence_id':'x','bad':1}])
    def test_explainability(self):
        r=build_explainable_review([{'code':'GAP','severity':'review_required','evidence_ids':['e1']}]); self.assertEqual(r['outcome'],'human_review_required')
    def test_explainability_invalid(self):
        with self.assertRaises(DecisionSupportError): build_explainable_review([{'unexpected':1}])
    def test_graph_links(self):
        r=build_clinical_knowledge_graph(self.meds,self.evidence); self.assertEqual(r['edge_count'],1)
    def test_graph_unresolved(self):
        m=[dict(self.meds[0],evidence_ids=['missing'])]; r=build_clinical_knowledge_graph(m,self.evidence); self.assertEqual(r['unresolved_edge_count'],1)
    def test_graph_duplicate_ids(self):
        with self.assertRaises(Exception): build_clinical_knowledge_graph(self.meds*2,self.evidence)
    def test_structural_validation(self):
        r=validate_clinical_assessment({'assessment_type':'x','persistence':'not_persisted','assessment_fingerprint':'a'*64,'findings':[]}); self.assertEqual(r['status'],'passed')
    def test_structural_validation_fail(self):
        r=validate_clinical_assessment({}); self.assertEqual(r['status'],'review_required')
    def test_unified_orchestration(self):
        r=assess_unified_clinical_intelligence(self.meds,self.evidence,self.monitor,['label']); self.assertEqual(r['assessment_type'],'unified_clinical_intelligence'); self.assertIn('knowledge_graph',r)
    def test_unified_missing_domain(self):
        r=assess_unified_clinical_intelligence(self.meds,self.evidence,self.monitor,['label','renal']); self.assertEqual(r['evidence_coverage']['missing_domains'],['renal'])
    def test_deterministic_fingerprint(self):
        a=assess_unified_clinical_intelligence(self.meds,self.evidence,self.monitor,['label']); b=assess_unified_clinical_intelligence(self.meds,self.evidence,self.monitor,['label']); self.assertEqual(a['assessment_fingerprint'],b['assessment_fingerprint'])
    def test_non_persistent(self):
        r=assess_unified_clinical_intelligence(self.meds,self.evidence,self.monitor,['label']); self.assertEqual(r['persistence'],'not_persisted')

if __name__=='__main__': unittest.main()

class TestUnifiedClinicalIntelligenceAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import threading
        from http.server import ThreadingHTTPServer
        from webapp.server import DhanvantariHandler
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),DhanvantariHandler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
        cls.base='http://127.0.0.1:%s'%cls.server.server_address[1]
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
    def post(self,path,payload):
        import json
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        req=Request(self.base+path,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
        try:
            with urlopen(req,timeout=3) as r:return r.status,json.loads(r.read())
        except HTTPError as e:return e.code,json.loads(e.read())
    def test_unified_api_success(self):
        med={'medication_id':'m1','active_ingredient':'example','route':'oral','dosage_form':'tablet','status':'active','evidence_ids':['e1']}
        ev={'evidence_id':'e1','source':'DailyMed','source_type':'label','status':'current','scope':'ingredient','domain':'label'}
        status,body=self.post('/api/clinical-intelligence/assess',{'medications':[med],'evidence_records':[ev],'monitoring_items':[],'required_domains':['label']})
        self.assertEqual(status,200); self.assertEqual(body['operation'],'unified_clinical_intelligence')
    def test_unified_api_rejects_unknown_fields(self):
        status,_=self.post('/api/clinical-intelligence/assess',{'medications':[],'evidence_records':[],'monitoring_items':[],'required_domains':[],'patient_id':'x'})
        self.assertEqual(status,400)
