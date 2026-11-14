import json,threading,unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from webapp.server import DhanvantariHandler
MED={'medication_id':'m1','active_ingredient':'sample','route':'oral','dosage_form':'tablet','status':'active','evidence_ids':['ev1']}
EV={'evidence_id':'ev1','source':'DailyMed','source_type':'label','status':'current','scope':'ingredient'}
MON={'monitoring_id':'mon1','medication_id':'m1','parameter':'supplied parameter','instruction':'supplied instruction','evidence_id':'ev1','status':'planned','due_date':'2026-12-01','source':'clinician_defined'}
class TestMedicationWorkflowAPI(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),DhanvantariHandler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.base='http://127.0.0.1:%s'%cls.server.server_address[1]
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=2)
 def post(self,path,payload):
  req=Request(self.base+path,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
  try:
   with urlopen(req,timeout=3) as r:return r.status,json.loads(r.read())
  except HTTPError as e:return e.code,json.loads(e.read())
 def test_evidence_quality_endpoint(self):
  s,b=self.post('/api/medications/evidence-quality',{'medications':[MED],'evidence_records':[EV],'as_of_date':'2026-11-01'});self.assertEqual(s,200);self.assertEqual(b['operation'],'medication_evidence_quality')
 def test_monitoring_endpoint(self):
  s,b=self.post('/api/medications/monitoring',{'monitoring_items':[MON],'as_of_date':'2026-11-01','medication_ids':['m1']});self.assertEqual(s,200);self.assertEqual(b['operation'],'medication_monitoring')
 def test_workflow_endpoint(self):
  s,b=self.post('/api/clinical-workflow/assess',{'medications':[MED],'evidence_records':[EV],'monitoring_items':[MON],'as_of_date':'2026-11-01'});self.assertEqual(s,200);self.assertEqual(b['operation'],'clinical_workflow_traceability')
 def test_unknown_field_rejected(self):
  s,_=self.post('/api/clinical-workflow/assess',{'medications':[MED],'evidence_records':[EV],'monitoring_items':[MON],'patient_id':'x'});self.assertEqual(s,400)
 def test_missing_required_field_rejected(self):
  s,_=self.post('/api/clinical-workflow/assess',{'medications':[MED],'evidence_records':[EV]});self.assertEqual(s,400)
 def test_invalid_monitoring_rejected(self):
  s,_=self.post('/api/medications/monitoring',{'monitoring_items':[{'bad':'x'}]});self.assertEqual(s,400)
if __name__=='__main__':unittest.main()
