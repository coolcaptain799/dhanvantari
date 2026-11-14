import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from webapp.server import DhanvantariHandler

class TestDoseRuleAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), DhanvantariHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
    def post(self, path, payload):
        req = Request(self.base + path, data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"}, method="POST")
        try:
            with urlopen(req, timeout=3) as r: return r.status, json.loads(r.read())
        except HTTPError as e: return e.code, json.loads(e.read())
    def rule(self):
        return {"rule_id":"approved-1","evidence_ids":["evidence-1"],"source_verified":True,"clinician_approved":True,"indication":"approved indication","route":"oral","dosage_form":"tablet","dose_basis":"mg_per_kg","dose_value":1,"dose_unit":"mg","frequency_per_day":1,"max_single_dose":100,"max_daily_dose":100}
    def inputs(self):
        return {"indication":"approved indication","route":"oral","dosage_form":"tablet","age_years":40,"weight_kg":50}
    def test_rule_validation_route(self):
        status, body = self.post("/api/dosing/rule/validate", {"dose_rule":self.rule()})
        self.assertEqual(status, 200); self.assertEqual(body["result"]["status"], "valid_structured_rule")
    def test_calculation_preview_route(self):
        status, body = self.post("/api/dosing/calculate-preview", {"dose_rule":self.rule(),"patient_inputs":self.inputs()})
        self.assertEqual(status, 200); self.assertEqual(body["result"]["calculation"]["single_dose"], 50)
        self.assertEqual(body["persistence"], "not_persisted")
    def test_unapproved_rule_blocked(self):
        rule=self.rule(); rule["clinician_approved"]=False
        status, body = self.post("/api/dosing/calculate-preview", {"dose_rule":rule,"patient_inputs":self.inputs()})
        self.assertEqual(status, 400); self.assertEqual(body["status"], "blocked")
    def test_strict_request_shape(self):
        status, body = self.post("/api/dosing/rule/validate", {"dose_rule":self.rule(),"patient_id":"x"})
        self.assertEqual(status, 400)
    def test_unknown_route_not_found(self):
        status, body = self.post("/api/dosing/nope", {})
        self.assertEqual(status, 404)

if __name__ == "__main__": unittest.main()
