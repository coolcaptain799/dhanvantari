import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from webapp.server import DhanvantariHandler


class CombinationDDIAPIIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), DhanvantariHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = "http://127.0.0.1:%s" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def post(self, payload):
        request = Request(
            self.base_url + "/api/ddi/combination-check",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    @patch("engine.combination_ddi.analyze_combination_ddi")
    @patch("engine.identity_resolver.resolve_medication_identity")
    def test_endpoint_resolves_both_products_and_returns_pair_assessment(self, resolve, analyze):
        resolve.side_effect = [
            {"status": "success", "type": "ingredient", "rxnorm_id": "101", "name": "ingredient-a", "tty": "IN"},
            {"status": "success", "type": "ingredient", "rxnorm_id": "202", "name": "ingredient-b", "tty": "IN"},
        ]
        analyze.return_value = {
            "status": "recommendations_found",
            "analysis_complete": True,
            "pair_count": 1,
            "evaluated_pair_count": 1,
            "pairs": [{"status": "recommendations_found", "evidence_count": 1}],
            "unresolved_components": [],
        }

        status, body = self.post({
            "perpetrator_product": "product-a",
            "affected_product": "product-b",
        })

        self.assertEqual(status, 200)
        self.assertEqual(body["assessment_type"], "component_wise_clinical_ddi")
        self.assertEqual(body["query"]["perpetrator_product"], "product-a")
        self.assertEqual(body["pair_count"], 1)
        self.assertEqual(resolve.call_count, 2)
        args = analyze.call_args.args
        self.assertEqual(args[0]["ingredients"][0]["rxnorm_id"], "101")
        self.assertEqual(args[1]["ingredients"][0]["rxnorm_id"], "202")

    def test_missing_product_is_rejected_before_resolution(self):
        with patch("engine.identity_resolver.resolve_medication_identity") as resolve:
            status, body = self.post({"perpetrator_product": "product-a"})
        self.assertEqual(status, 400)
        self.assertIn("affected_product", body["message"])
        resolve.assert_not_called()

    @patch("engine.combination_ddi.analyze_combination_ddi")
    @patch("engine.identity_resolver.resolve_medication_identity")
    def test_unresolved_identity_returns_incomplete_not_safe(self, resolve, analyze):
        resolve.side_effect = [
            {"status": "success", "type": "ingredient", "rxnorm_id": "101", "name": "ingredient-a", "tty": "IN"},
            {"status": "ambiguous", "type": "product_or_brand"},
        ]
        analyze.return_value = {
            "status": "identity_incomplete",
            "analysis_complete": False,
            "pair_count": 0,
            "evaluated_pair_count": 0,
            "pairs": [],
            "unresolved_components": [],
        }
        status, body = self.post({
            "perpetrator_product": "product-a",
            "affected_product": "ambiguous-product",
        })
        self.assertEqual(status, 422)
        self.assertFalse(body["analysis_complete"])
        self.assertEqual(body["status"], "identity_incomplete")


if __name__ == "__main__":
    unittest.main()
