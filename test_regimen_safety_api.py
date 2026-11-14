import json, threading, unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from webapp.server import DhanvantariHandler

class TestRegimenSafetyAPI(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),DhanvantariHandler); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start(); cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
 @classmethod
 def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
 def post(self,payload):
  req=Request(self.base+'/api/regimen/safety-assess',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
  try:
   with urlopen(req,timeout=3) as r:return r.status,json.loads(r.read())
  except HTTPError as e:return e.code,json.loads(e.read())
 def test_valid_request(self):
  item={'medicine_id':'m1','active_ingredient':'metformin','route':'oral','dosage_form':'tablet'}
  status,body=self.post({'regimen':[item]}); self.assertEqual(status,200); self.assertEqual(body['result']['status'],'no_structured_conflict_detected')
 def test_duplicate_flag(self):
  item={'medicine_id':'m1','active_ingredient':'metformin','route':'oral','dosage_form':'tablet'}
  status,body=self.post({'regimen':[item,{**item,'medicine_id':'m2'}]}); self.assertEqual(status,200); self.assertEqual(body['result']['finding_count'],1)
 def test_invalid_shape(self):
  status,body=self.post({'regimen':[]}); self.assertEqual(status,400); self.assertEqual(body['status'],'blocked')
 def test_unknown_request_field(self):
  status,_=self.post({'regimen':[{'medicine_id':'m1','active_ingredient':'x','route':'oral','dosage_form':'tablet'}],'patient_id':'x'}); self.assertEqual(status,400)
