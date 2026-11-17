"""HTTP smoke and SQLite persistence integration tests for Dhanvantari."""

import json
import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from database.profile_repository import save_profile
from webapp.server import create_server


PROJECT_ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"


class DhanvantariWebApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_dhanvantari.db"
        with closing(sqlite3.connect(self.db_path)) as connection:
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            connection.commit()
        self.database_patch = patch(
            "database.profile_repository.DEFAULT_DB_PATH", self.db_path
        )
        self.database_patch.start()
        self.addCleanup(self.database_patch.stop)
        self.addCleanup(self.temp_dir.cleanup)

    def get_json(self, path):
        with urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=3) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    @staticmethod
    def make_ingredient_record(name="acetaminophen", rxnorm_id="161"):
        return {
            "schema_version": "2.0",
            "profile_type": "active_ingredient",
            "identity": {
                "identity_type": "ingredient",
                "resolution_scope": "direct_ingredient",
                "generic_name": name,
                "ingredient_rxnorm_id": rxnorm_id,
            },
            "chemistry": {"pubchem_cid": "1983"},
            "evidence": {"sources": ["test source"]},
        }

    @staticmethod
    def make_product_record(name="acetaminophen", product_rxnorm_id="123456"):
        return {
            "schema_version": "2.0",
            "profile_type": "product",
            "identity": {
                "identity_type": "product_or_brand",
                "resolution_scope": "single_ingredient_product",
                "product_name": name,
                "product_rxnorm_id": product_rxnorm_id,
            },
            "evidence": {"sources": ["test product source"]},
        }

    def test_homepage_serves_application_shell(self):
        with urlopen(f"http://127.0.0.1:{self.port}/", timeout=3) as response:
            body = response.read().decode("utf-8")
        self.assertEqual(response.status, 200)
        self.assertIn("Medication Understanding", body)
        self.assertIn("/assets/app.js", body)
        self.assertIn('id="application-content" hidden', body)
        self.assertIn('id="logout-button"', body)




    def test_auth_session_reports_auth_requirement_without_exposing_session_token(self):
        with patch.dict(os.environ, {"DHANVANTARI_AUTH_REQUIRED": "1"}, clear=False):
            status, payload = self.get_json("/api/auth/session")
        self.assertEqual(status, 200)
        self.assertTrue(payload["auth_required"])
        self.assertFalse(payload["authenticated"])
        self.assertNotIn("token", payload)

    def test_browser_logout_expires_http_only_session_cookie(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "a" * 40,
            "DHANVANTARI_WEB_PASSWORD": "correct horse battery staple",
            "DHANVANTARI_SESSION_SECRET": "s" * 40,
        }, clear=False):
            request = Request(
                f"http://127.0.0.1:{self.port}/api/auth/logout",
                data=b"",
                headers={"Content-Length": "0"},
                method="POST",
            )
            with urlopen(request, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
                cookie = response.headers.get("Set-Cookie", "")
            self.assertEqual(payload["authenticated"], False)
            self.assertIn("Max-Age=0", cookie)
            self.assertIn("HttpOnly", cookie)
            self.assertIn("SameSite=Strict", cookie)

    def test_browser_session_expiry_returns_to_login_and_clears_visible_results(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        self.assertIn("function showSessionExpired()", javascript)
        self.assertIn('application.hidden = true;', javascript)
        self.assertIn('loginPanel.hidden = false;', javascript)
        self.assertIn('results.replaceChildren();', javascript)
        self.assertIn('Your session has expired. Please sign in again.', javascript)
        self.assertIn("async function readApiJson(response)", javascript)
        self.assertGreaterEqual(javascript.count("await readApiJson(response)"), 3)

    def test_medicine_search_has_bounded_timeout_and_progress_feedback(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        self.assertIn("const searchTimeoutMs = 120000;", javascript)
        self.assertIn("new AbortController()", javascript)
        self.assertIn("window.setInterval", javascript)
        self.assertIn("window.clearTimeout(timeoutId)", javascript)
        self.assertIn("window.clearInterval(progressId)", javascript)
        self.assertIn("This medicine lookup exceeded 2 minutes.", javascript)

    def test_scientific_experience_sections_are_present_and_wired(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        html = (Path(STATIC_DIR) / "index.html").read_text(encoding="utf-8")
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        stylesheet = (Path(STATIC_DIR) / "app.css").read_text(encoding="utf-8")
        for element_id in (
            "molecular-facts", "pharmacodynamics-content", "journey-stage",
            "journey-play", "journey-evidence", "pk-parameter-grid",
            "admet-detail-content",
        ):
            self.assertIn(element_id, html)
            self.assertIn(element_id, javascript)
        self.assertIn("renderScientificExperience(record)", javascript)
        self.assertIn("journey-particle", stylesheet)
        self.assertIn("A concentration-time curve is not fabricated", javascript)
        self.assertIn("IUPAC chemical name", javascript)
        self.assertIn("PubChem compound ID", javascript)
        self.assertIn("iupac_name", javascript)


    def test_metadata_only_admet_is_not_presented_as_available(self):
        from engine.unified_medicine_profile import build_unified_medicine_profile_summary
        record = {
            "admet": {
                "prediction_status": "not_assessed",
                "interpretation_policy": {"missing_values_are_not_negative_findings": True},
                "absorption": {"permeability": [], "transporters": [], "evidence": []},
                "toxicity": {"data_status": "not_assessed", "hepatotoxicity": [], "evidence": []},
            }
        }
        summary = build_unified_medicine_profile_summary(record)
        self.assertEqual(summary["domains"]["admet"]["status"], "not_reported")


    def test_quantitative_pk_evidence_panel_is_present_and_wired(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        html = (Path(STATIC_DIR) / "index.html").read_text(encoding="utf-8")
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        self.assertIn("pk-observation-list", html)
        self.assertIn("pk.quantitative_parameters", javascript)
        self.assertIn("Field-level ADME evidence and provenance", javascript)
        self.assertIn("source_text", javascript)


    def test_molecular_viewer_is_initialized_after_results_panel_is_visible(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        show_record = javascript.split("function showRecord(record, query) {", 1)[1].split("function summarizeSection", 1)[0]
        self.assertLess(show_record.index("results.hidden = false;"), show_record.index("renderMolecularStructure(record);"))
        self.assertIn("window.requestAnimationFrame", javascript)
        self.assertIn("viewer.resize();", javascript)

    def test_combination_ddi_controls_are_present_and_wired(self):
        from pathlib import Path
        from webapp.server import STATIC_DIR
        html = (Path(STATIC_DIR) / "index.html").read_text(encoding="utf-8")
        javascript = (Path(STATIC_DIR) / "app.js").read_text(encoding="utf-8")
        self.assertIn("ddi-combination-form", html)
        self.assertIn("ddi-perpetrator-product", html)
        self.assertIn("ddi-affected-product", html)
        self.assertIn("/api/ddi/combination-check", javascript)
        self.assertIn("ddi-combination-button", javascript)

    def test_health_endpoint(self):
        status, payload = self.get_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

    def test_source_registry_endpoint_is_explicitly_non_live(self):
        status, payload = self.get_json("/api/sources/registry")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "success")
        self.assertFalse(payload["live_availability_checked"])
        self.assertIn("DailyMed", payload["sources"])

    def test_remote_binding_is_disabled_without_explicit_opt_in(self):
        with patch.dict(os.environ, {"DHANVANTARI_ALLOW_REMOTE": "0"}, clear=False):
            with self.assertRaises(RuntimeError):
                create_server("0.0.0.0", 0)

    def test_json_response_serializes_adme_evidence_as_structured_data(self):
        from webapp.server import DhanvantariHandler
        import json as json_module
        from engine.adme_evidence import ADMEEvidence

        evidence = ADMEEvidence(
            value="label statement", unit=None, source="DailyMed",
            source_priority=2, evidence_type="regulatory_label",
            evidence={"section": "12.3"},
        )
        # Supported domain dataclasses must retain their declared structure.
        handler = object.__new__(DhanvantariHandler)
        captured = {}
        handler._send_bytes = lambda status, body, content_type: captured.update(
            status=status, body=body, content_type=content_type
        )
        handler._send_json(200, {"evidence": evidence})
        self.assertEqual(captured["status"], 200)
        payload = json_module.loads(captured["body"].decode("utf-8"))
        self.assertEqual(payload["evidence"]["source"], "DailyMed")
        self.assertEqual(payload["evidence"]["evidence"]["section"], "12.3")

    def test_empty_search_is_rejected_before_engine_call(self):
        with patch("webapp.server.aggregate_medicine_dict") as aggregate:
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://127.0.0.1:{self.port}/api/medicine?q=%20%20", timeout=3)
            self.assertEqual(raised.exception.code, 400)
            payload = json.loads(raised.exception.read().decode("utf-8"))
        aggregate.assert_not_called()
        self.assertEqual(payload["status"], "error")

    def test_medicine_endpoint_returns_engine_record(self):
        expected = {"identity": {"generic_name": "acetaminophen"}, "evidence": {"sources": []}}
        with patch("webapp.server.aggregate_medicine_dict", return_value=expected) as aggregate:
            status, payload = self.get_json("/api/medicine?q=acetaminophen")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["record"], expected)
        aggregate.assert_called_once_with("acetaminophen")

    def test_medicine_lookup_failure_does_not_leak_internal_exception_details(self):
        secret_detail = "upstream failure with PRIVATE_PROVIDER_TOKEN"
        with patch("webapp.server.aggregate_medicine_dict", side_effect=RuntimeError(secret_detail)):
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://127.0.0.1:{self.port}/api/medicine?q=metformin", timeout=3)
        self.assertEqual(raised.exception.code, 502)
        payload = json.loads(raised.exception.read().decode("utf-8"))
        self.assertEqual(payload["code"], "MEDICINE_LOOKUP_FAILED")
        self.assertNotIn("detail", payload)
        self.assertNotIn("PRIVATE_PROVIDER_TOKEN", json.dumps(payload))

    def test_oversized_search_is_rejected(self):
        query = "x" * 161
        with patch("webapp.server.aggregate_medicine_dict") as aggregate:
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://127.0.0.1:{self.port}/api/medicine?q={query}", timeout=3)
            self.assertEqual(raised.exception.code, 400)
        aggregate.assert_not_called()

    def test_successful_profile_is_saved_and_reused_from_cache(self):
        generated_record = self.make_ingredient_record()
        with patch(
            "webapp.server.aggregate_medicine_dict", return_value=generated_record
        ) as aggregate:
            first_status, first_payload = self.get_json("/api/medicine?q=acetaminophen")
            second_status, second_payload = self.get_json("/api/medicine?q=acetaminophen")

        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)
        self.assertEqual(first_payload["record"], generated_record)
        self.assertEqual(second_payload["record"], generated_record)
        aggregate.assert_called_once_with("acetaminophen")

        with closing(sqlite3.connect(self.db_path)) as connection:
            rows = connection.execute(
                "SELECT profile_type, ingredient_rxnorm_id, product_rxnorm_id, last_verified_at "
                "FROM medicine_profiles"
            ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "active_ingredient")
        self.assertEqual(rows[0][1], "161")
        self.assertIsNone(rows[0][2])
        self.assertTrue(rows[0][3])

    def test_expired_cache_entry_triggers_aggregation_and_refresh(self):
        stale_record = self.make_ingredient_record()
        stale_time = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        save_profile(
            stale_record,
            profile_type="active_ingredient",
            resolution_scope="direct_ingredient",
            canonical_name="acetaminophen",
            ingredient_rxnorm_id="161",
            pubchem_cid="1983",
            last_verified_at=stale_time,
        )
        refreshed_record = self.make_ingredient_record()
        refreshed_record["evidence"] = {"sources": ["refreshed test source"]}

        with patch(
            "webapp.server.aggregate_medicine_dict", return_value=refreshed_record
        ) as aggregate:
            status, payload = self.get_json("/api/medicine?q=acetaminophen")

        self.assertEqual(status, 200)
        self.assertEqual(payload["record"], refreshed_record)
        aggregate.assert_called_once_with("acetaminophen")

        with closing(sqlite3.connect(self.db_path)) as connection:
            fresh_count = connection.execute(
                "SELECT COUNT(*) FROM medicine_profiles "
                "WHERE normalized_name = 'acetaminophen' "
                "AND last_verified_at > ?",
                (stale_time,),
            ).fetchone()[0]
        self.assertEqual(fresh_count, 1)

    def test_ambiguous_name_across_ingredient_and_product_does_not_use_cache(self):
        save_profile(
            self.make_ingredient_record(),
            profile_type="active_ingredient",
            resolution_scope="direct_ingredient",
            canonical_name="acetaminophen",
            ingredient_rxnorm_id="161",
            pubchem_cid="1983",
            last_verified_at=datetime.now(timezone.utc).isoformat(),
        )
        save_profile(
            self.make_product_record(),
            profile_type="product",
            resolution_scope="single_ingredient_product",
            canonical_name="acetaminophen",
            product_rxnorm_id="123456",
            last_verified_at=datetime.now(timezone.utc).isoformat(),
        )
        live_record = self.make_ingredient_record()
        live_record["evidence"] = {"sources": ["live aggregation"]}

        with patch(
            "webapp.server.aggregate_medicine_dict", return_value=live_record
        ) as aggregate:
            status, payload = self.get_json("/api/medicine?q=acetaminophen")

        self.assertEqual(status, 200)
        self.assertEqual(payload["record"], live_record)
        aggregate.assert_called_once_with("acetaminophen")

    def test_product_cache_is_not_mistaken_for_ingredient_cache(self):
        product_record = self.make_product_record(name="aspirin", product_rxnorm_id="777")
        save_profile(
            product_record,
            profile_type="product",
            resolution_scope="single_ingredient_product",
            canonical_name="aspirin",
            product_rxnorm_id="777",
            last_verified_at=datetime.now(timezone.utc).isoformat(),
        )
        live_ingredient_record = self.make_ingredient_record(name="aspirin", rxnorm_id="1191")

        with patch(
            "webapp.server.aggregate_medicine_dict", return_value=live_ingredient_record
        ) as aggregate:
            status, payload = self.get_json("/api/medicine?q=aspirin")

        self.assertEqual(status, 200)
        self.assertEqual(payload["record"], live_ingredient_record)
        aggregate.assert_called_once_with("aspirin")


    def test_production_browser_login_sets_http_only_session_and_unlocks_api(self):
        env = {
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "a" * 40,
            "DHANVANTARI_WEB_PASSWORD": "correct horse battery staple",
            "DHANVANTARI_SESSION_SECRET": "s" * 40,
        }
        expected = {"identity": {"generic_name": "acetaminophen"}, "evidence": {"sources": []}}
        with patch.dict(os.environ, env, clear=False):
            login = Request(
                f"http://127.0.0.1:{self.port}/api/auth/login",
                data=json.dumps({"password": env["DHANVANTARI_WEB_PASSWORD"]}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(login, timeout=3) as response:
                self.assertEqual(response.status, 200)
                cookie = response.headers.get("Set-Cookie")
                self.assertIn("HttpOnly", cookie)
                self.assertIn("SameSite=Strict", cookie)
                self.assertNotIn("Secure", cookie)
            with patch("webapp.server.aggregate_medicine_dict", return_value=expected):
                request = Request(
                    f"http://127.0.0.1:{self.port}/api/medicine?q=acetaminophen",
                    headers={"Cookie": cookie.split(";", 1)[0]},
                )
                with urlopen(request, timeout=3) as response:
                    payload = json.loads(response.read().decode())
                    self.assertEqual(response.status, 200)
                    self.assertEqual(payload["status"], "success")

    def test_production_browser_login_rejects_wrong_password(self):
        env = {
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "a" * 40,
            "DHANVANTARI_WEB_PASSWORD": "correct horse battery staple",
            "DHANVANTARI_SESSION_SECRET": "s" * 40,
        }
        with patch.dict(os.environ, env, clear=False):
            request = Request(
                f"http://127.0.0.1:{self.port}/api/auth/login",
                data=json.dumps({"password": "incorrect"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as raised:
                urlopen(request, timeout=3)
            self.assertEqual(raised.exception.code, 401)

    def test_production_api_rejects_missing_browser_session(self):
        with patch.dict(os.environ, {
            "DHANVANTARI_AUTH_REQUIRED": "1",
            "DHANVANTARI_API_TOKEN": "a" * 40,
        }, clear=False):
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://127.0.0.1:{self.port}/api/medicine?q=acetaminophen", timeout=3)
            self.assertEqual(raised.exception.code, 401)


    def test_session_secret_is_independent_from_api_token(self):
        from webapp.server import _make_session_token, _session_secret, _valid_session_token

        env = {
            "DHANVANTARI_API_TOKEN": "a" * 40,
        }
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(_session_secret(), b"")
            with self.assertRaises(RuntimeError):
                _make_session_token()
            self.assertFalse(_valid_session_token("not-a-session"))

    def test_session_signing_requires_dedicated_secret_of_minimum_length(self):
        from webapp.server import _make_session_token, _session_secret, _valid_session_token

        with patch.dict(os.environ, {
            "DHANVANTARI_API_TOKEN": "a" * 64,
            "DHANVANTARI_SESSION_SECRET": "short",
        }, clear=True):
            self.assertEqual(_session_secret(), b"")
            with self.assertRaises(RuntimeError):
                _make_session_token()

        with patch.dict(os.environ, {
            "DHANVANTARI_API_TOKEN": "a" * 64,
            "DHANVANTARI_SESSION_SECRET": "s" * 40,
        }, clear=True):
            token = _make_session_token()
            self.assertTrue(_valid_session_token(token))

    def test_browser_login_rate_limits_repeated_incorrect_passwords(self):
        from webapp.server import _LOGIN_ATTEMPTS, _LOGIN_ATTEMPTS_LOCK
        env = {
            "DHANVANTARI_WEB_PASSWORD": "correct horse battery staple",
            "DHANVANTARI_SESSION_SECRET": "s" * 40,
        }
        with _LOGIN_ATTEMPTS_LOCK:
            _LOGIN_ATTEMPTS.clear()
        try:
            with patch.dict(os.environ, env, clear=False):
                for attempt in range(4):
                    request = Request(
                        f"http://127.0.0.1:{self.port}/api/auth/login",
                        data=json.dumps({"password": "incorrect"}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with self.assertRaises(HTTPError) as raised:
                        urlopen(request, timeout=3)
                    self.assertEqual(raised.exception.code, 401, f"attempt {attempt + 1}")
                request = Request(
                    f"http://127.0.0.1:{self.port}/api/auth/login",
                    data=json.dumps({"password": "incorrect"}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as raised:
                    urlopen(request, timeout=3)
                self.assertEqual(raised.exception.code, 429)
                self.assertGreater(int(raised.exception.headers["Retry-After"]), 0)
                payload = json.loads(raised.exception.read().decode())
                self.assertIn("Too many sign-in attempts", payload["message"])
        finally:
            with _LOGIN_ATTEMPTS_LOCK:
                _LOGIN_ATTEMPTS.clear()

    def test_signed_browser_session_rejects_tampering_and_expiry(self):
        from webapp.server import _make_session_token, _valid_session_token
        from datetime import datetime, timedelta, timezone
        with patch.dict(os.environ, {"DHANVANTARI_SESSION_SECRET": "z" * 40}, clear=False):
            now = datetime.now(timezone.utc)
            token = _make_session_token(now)
            self.assertTrue(_valid_session_token(token, now))
            self.assertFalse(_valid_session_token(token + "x", now))
            self.assertFalse(_valid_session_token(token, now + timedelta(hours=9)))


if __name__ == "__main__":
    unittest.main(verbosity=2)