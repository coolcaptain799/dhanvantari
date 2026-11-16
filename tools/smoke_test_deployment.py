"""Public HTTPS smoke test for a deployed Dhanvantari instance.

Run: python tools/smoke_test_deployment.py --url https://your-service.onrender.com
Optional credential checks: set DHANVANTARI_SMOKE_PASSWORD in the environment.
The password, cookies, response bodies and database details are never printed.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener


def validate_base_url(value: str, allow_http: bool = False) -> str:
    parsed = urlsplit((value or "").strip())
    schemes = {"https", "http"} if allow_http else {"https"}
    if parsed.scheme.lower() not in schemes:
        raise ValueError("Use HTTPS (HTTP is allowed only with --allow-http).")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provide a host without embedded credentials.")
    if parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ValueError("Provide the service origin only, without path/query/fragment.")
    return f"{parsed.scheme.lower()}://{parsed.netloc}"


def cookie_security_gaps(set_cookie: str, require_secure: bool = True) -> list[str]:
    value = (set_cookie or "").lower()
    required = ["httponly", "samesite=strict"]
    if require_secure:
        required.append("secure")
    return [attribute for attribute in required if attribute not in value]


class DeploymentSmokeTest:
    def __init__(self, base_url: str, password: str = "", timeout: int = 15, allow_http: bool = False):
        self.base_url = validate_base_url(base_url, allow_http=allow_http)
        self.allow_http = allow_http
        self.password = password
        self.timeout = timeout
        self.opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.results: list[tuple[str, bool, bool, str]] = []

    def request(self, path: str, method: str = "GET", payload: dict | None = None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json, text/html, */*", "User-Agent": "Dhanvantari-Smoke-Test/1.0"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            response = self.opener.open(req, timeout=self.timeout)
        except HTTPError as exc:
            response = exc
        with response:
            if not self.allow_http and urlsplit(response.geturl()).scheme != "https":
                raise RuntimeError("HTTPS downgrade redirect")
            raw = response.read()
            data = None
            if "json" in response.headers.get("Content-Type", ""):
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
            return response.status, response.headers, raw, data

    def check(self, name: str, passed: bool, detail: str):
        self.results.append((name, passed, False, detail))
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")

    def skip(self, name: str, detail: str):
        self.results.append((name, True, True, detail))
        print(f"[SKIP] {name}: {detail}")

    def run(self) -> int:
        print("Dhanvantari deployment smoke test —", self.base_url)
        try:
            status, _, body, _ = self.request("/")
            self.check("HTTPS homepage", status == 200 and b"Medication Understanding" in body,
                       f"HTTP {status}; application shell present={b'Medication Understanding' in body}")

            for path, mime in (("/assets/app.css", "text/css"), ("/assets/app.js", "javascript")):
                status, headers, body, _ = self.request(path)
                good = status == 200 and bool(body) and mime in headers.get("Content-Type", "").lower()
                self.check("Static asset " + path, good, f"HTTP {status}; non-empty={bool(body)}; content-type valid={mime in headers.get('Content-Type', '').lower()}")

            status, _, _, data = self.request("/api/health")
            self.check("Liveness", status == 200 and isinstance(data, dict) and data.get("status") == "ok",
                       f"HTTP {status}; status={(data or {}).get('status', 'unavailable')}")

            status, _, _, data = self.request("/api/health/ready")
            self.check("PostgreSQL-backed readiness", status == 200 and isinstance(data, dict) and data.get("status") == "ready",
                       f"HTTP {status}; status={(data or {}).get('status', 'unavailable')}")

            status, _, _, session = self.request("/api/auth/session")
            session_ok = status == 200 and isinstance(session, dict) and session.get("status") == "success"
            auth_required = bool((session or {}).get("auth_required"))
            self.check("Protected browser session", session_ok and auth_required,
                       f"HTTP {status}; auth required={auth_required}")

            if not self.password:
                self.skip("Login, cookie and logout cycle", "Set DHANVANTARI_SMOKE_PASSWORD to run credential checks.")
            else:
                status, headers, _, data = self.request("/api/auth/login", "POST", {"password": self.password})
                gaps = cookie_security_gaps(headers.get("Set-Cookie", ""))
                login_ok = status == 200 and isinstance(data, dict) and data.get("authenticated") is True
                self.check("Browser sign-in", login_ok, f"HTTP {status}; authenticated={bool((data or {}).get('authenticated'))}")
                self.check("Secure session cookie", login_ok and not gaps,
                           "HttpOnly, SameSite=Strict and Secure present" if not gaps else "Missing attributes: " + ", ".join(gaps))
                status, _, _, session = self.request("/api/auth/session")
                active = status == 200 and isinstance(session, dict) and session.get("authenticated") is True
                self.check("Authenticated session", active, f"HTTP {status}; authenticated={active}")
                status, headers, _, data = self.request("/api/auth/logout", "POST", {})
                cleared = "max-age=0" in headers.get("Set-Cookie", "").lower()
                logged_out = status == 200 and isinstance(data, dict) and data.get("authenticated") is False and cleared
                self.check("Browser logout", logged_out, f"HTTP {status}; cookie cleared={cleared}")
                status, _, _, session = self.request("/api/auth/session")
                signed_out = status == 200 and isinstance(session, dict) and session.get("authenticated") is False
                self.check("Post-logout session", signed_out, f"HTTP {status}; authenticated={bool((session or {}).get('authenticated'))}")
        except (URLError, TimeoutError, OSError, RuntimeError, ValueError) as exc:
            self.check("Smoke test execution", False, type(exc).__name__)

        failed = sum(not passed for _, passed, _, _ in self.results)
        skipped = sum(skipped for _, _, skipped, _ in self.results)
        print(f"\nSummary: {len(self.results) - failed - skipped} passed, {failed} failed, {skipped} skipped")
        return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test a deployed Dhanvantari HTTPS service.")
    parser.add_argument("--url", required=True, help="Public HTTPS service origin, without a path.")
    parser.add_argument("--allow-http", action="store_true", help="Permit HTTP only for local testing.")
    args = parser.parse_args(argv)
    try:
        url = validate_base_url(args.url, allow_http=args.allow_http)
    except ValueError as exc:
        parser.error(str(exc))
    return DeploymentSmokeTest(url, os.environ.get("DHANVANTARI_SMOKE_PASSWORD", ""), allow_http=args.allow_http).run()


if __name__ == "__main__":
    raise SystemExit(main())
