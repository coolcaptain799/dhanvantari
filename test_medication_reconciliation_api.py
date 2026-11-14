import json, threading, unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from webapp.server import DhanvantariHandler

class TestMedicationBatchAPI(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),DhanvantariHandler); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start(); cls.base='http://127.0.0.1:%s'%cls.server.server_address[1]
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
 def post(self,path,payload):
  req=Request(self.base+path,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
  try:
   with urlopen(req,timeout=3) as r:return r.status,json.loads(r.read())
  except HTTPError as e:return e.code,json.loads(e.read())
 def meds(self):
  return [{'medication_id':'m1','active_ingredient':'x','route':'oral','dosage_form':'tablet','status':'active','start_date':'2026-01-01'}]
 def test_reconcile_endpoint(self):
  s,b=self.post('/api/medications/reconcile',{'medications':self.meds(),'as_of_date':'2026-02-01'}); self.assertEqual(s,200); self.assertEqual(b['operation'],'medication_reconciliation')
 def test_timeline_endpoint(self):
  s,b=self.post('/api/medications/timeline',{'medications':self.meds(),'window_start':'2026-01-01','window_end':'2026-02-01'}); self.assertEqual(s,200); self.assertEqual(b['operation'],'medication_timeline')
 def test_unified_endpoint(self):
  s,b=self.post('/api/patient-medication-safety/assess',{'medications':self.meds()}); self.assertEqual(s,200); self.assertEqual(b['operation'],'unified_patient_medication_safety')
 def test_unknown_field_rejected(self):
  s,_=self.post('/api/medications/reconcile',{'medications':self.meds(),'patient_id':'secret'}); self.assertEqual(s,400)
 def test_bad_timeline_window_rejected(self):
  s,_=self.post('/api/medications/timeline',{'medications':self.meds(),'window_start':'2026-02-01','window_end':'2026-01-01'}); self.assertEqual(s,400)
if __name__=='__main__': unittest.main()
