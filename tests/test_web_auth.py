"""WebUI authentication and public-origin boundary tests."""

import os
from dataclasses import replace
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from web import auth, server


AUTH_ENV_KEYS = (
    "GROK_REGISTER_AUTH_USERNAME",
    "GROK_REGISTER_AUTH_PASSWORD",
    "GROK_REGISTER_SESSION_SECRET",
    "GROK_REGISTER_SESSION_TTL_SECONDS",
    "GROK_REGISTER_ALLOWED_HOSTS",
)


def _request(host: str, origin: str, scheme: str = "https") -> Request:
    return Request({
        "type": "http",
        "method": "POST",
        "path": "/api/config",
        "raw_path": b"/api/config",
        "query_string": b"",
        "headers": [
            (b"host", host.encode("ascii")),
            (b"origin", origin.encode("ascii")),
        ],
        "scheme": scheme,
        "server": (host, 443),
        "client": ("127.0.0.1", 12345),
    })


class AuthEnvironmentMixin:
    def setUp(self):
        self._saved_auth_env = {key: os.environ.get(key) for key in AUTH_ENV_KEYS}
        for key in AUTH_ENV_KEYS:
            os.environ.pop(key, None)

    def tearDown(self):
        for key, value in self._saved_auth_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def enable_auth(self):
        os.environ.update({
            "GROK_REGISTER_AUTH_USERNAME": "admin",
            "GROK_REGISTER_AUTH_PASSWORD": "correct horse battery staple",
            "GROK_REGISTER_SESSION_SECRET": "session-secret-with-enough-entropy",
            "GROK_REGISTER_SESSION_TTL_SECONDS": "43200",
        })


class AuthSessionTests(AuthEnvironmentMixin, unittest.TestCase):
    def test_issue_and_verify_session(self):
        self.enable_auth()
        settings = auth.load_settings()
        token = auth.issue_session(settings, now=1000)

        self.assertEqual(auth.verify_session(settings, token, now=1001), "admin")

    def test_expired_session_is_rejected(self):
        self.enable_auth()
        settings = auth.load_settings()
        token = auth.issue_session(settings, now=1000)

        self.assertIsNone(auth.verify_session(settings, token, now=1000 + settings.ttl_seconds + 1))

    def test_tampered_session_is_rejected(self):
        self.enable_auth()
        settings = auth.load_settings()
        token = auth.issue_session(settings, now=1000)
        replacement = "A" if token[-1] != "A" else "B"

        self.assertIsNone(auth.verify_session(settings, token[:-1] + replacement, now=1001))

    def test_password_or_secret_change_invalidates_session(self):
        self.enable_auth()
        settings = auth.load_settings()
        token = auth.issue_session(settings, now=1000)
        for changed in (replace(settings, password="new-password"),
                        replace(settings, session_secret="different-session-secret")):
            self.assertIsNone(auth.verify_session(changed, token, now=1001))

    def test_sessions_issued_in_same_second_are_distinct(self):
        self.enable_auth()
        settings = auth.load_settings()
        first = auth.issue_session(settings, now=1000)
        second = auth.issue_session(settings, now=1000)
        self.assertNotEqual(first, second)
        self.assertEqual(auth.verify_session(settings, first, now=1001), "admin")
        self.assertEqual(auth.verify_session(settings, second, now=1001), "admin")

    def test_credentials_compare_both_fields(self):
        self.enable_auth()
        settings = auth.load_settings()

        self.assertTrue(auth.authenticate(settings, "admin", "correct horse battery staple"))
        self.assertFalse(auth.authenticate(settings, "admin", "wrong"))
        self.assertFalse(auth.authenticate(settings, "other", "correct horse battery staple"))

    def test_enabled_auth_requires_session_secret(self):
        self.enable_auth()
        os.environ.pop("GROK_REGISTER_SESSION_SECRET")

        with self.assertRaises(auth.AuthConfigurationError):
            auth.validate_settings(auth.load_settings())

    def test_disabled_auth_is_valid(self):
        settings = auth.load_settings()

        self.assertFalse(settings.enabled)
        self.assertIs(auth.validate_settings(settings), settings)


class WebAuthTests(AuthEnvironmentMixin, unittest.TestCase):
    def test_protected_api_requires_login(self):
        self.enable_auth()
        client = TestClient(server.app)

        self.assertEqual(client.get("/api/status").status_code, 401)
        login = client.post("/api/auth/login", json={
            "username": "admin",
            "password": "correct horse battery staple",
        })
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()["authenticated"])
        self.assertEqual(client.get("/api/status").status_code, 200)

    def test_wrong_login_is_rejected(self):
        self.enable_auth()
        client = TestClient(server.app)

        response = client.post("/api/auth/login", json={
            "username": "admin",
            "password": "wrong",
        })

        self.assertEqual(response.status_code, 401)

    def test_logout_clears_session(self):
        self.enable_auth()
        client = TestClient(server.app)
        client.post("/api/auth/login", json={
            "username": "admin",
            "password": "correct horse battery staple",
        })

        token = client.cookies.get(auth.COOKIE_NAME)
        other = TestClient(server.app)
        other.post("/api/auth/login", json={
            "username": "admin", "password": "correct horse battery staple",
        })
        self.assertEqual(client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(client.get("/api/status").status_code, 401)
        self.assertIsNone(auth.verify_session(auth.load_settings(), token))
        self.assertEqual(other.get("/api/status").status_code, 200)

    def test_tampered_cookie_is_rejected(self):
        self.enable_auth()
        client = TestClient(server.app)

        response = client.get("/api/status", headers={
            "cookie": auth.COOKIE_NAME + "=tampered",
        })

        self.assertEqual(response.status_code, 401)

    def test_auth_disabled_preserves_local_mode(self):
        client = TestClient(server.app)

        status = client.get("/api/auth/status")
        self.assertEqual(status.status_code, 200)
        self.assertFalse(status.json()["enabled"])
        self.assertTrue(status.json()["authenticated"])
        self.assertEqual(client.get("/api/status").status_code, 200)

    def test_non_local_hosts_require_authentication(self):
        with patch.dict(os.environ, {"GROK_REGISTER_ALLOWED_HOSTS": "public.example"}):
            client = TestClient(server.app)
            self.assertEqual(client.get("/api/auth/status").status_code, 503)
            self.assertEqual(client.get("/api/status").status_code, 503)

    def test_wildcard_hosts_are_rejected(self):
        self.enable_auth()
        with patch.dict(os.environ, {"GROK_REGISTER_ALLOWED_HOSTS": "*"}):
            self.assertEqual(TestClient(server.app).get("/api/auth/status").status_code, 503)

    def test_invalid_json_returns_bad_request(self):
        self.enable_auth()
        response = TestClient(server.app).post("/api/auth/login", content="{")
        self.assertEqual(response.status_code, 400)

    def test_disabled_logout_remains_authenticated(self):
        response = TestClient(server.app).post("/api/auth/logout")
        self.assertTrue(response.json()["authenticated"])

    def test_secure_cookie_is_set_behind_https(self):
        self.enable_auth()
        client = TestClient(server.app, base_url="https://testserver")

        response = client.post("/api/auth/login", json={
            "username": "admin",
            "password": "correct horse battery staple",
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn("secure", response.headers["set-cookie"].lower())
        self.assertIn("httponly", response.headers["set-cookie"].lower())
        self.assertIn("samesite=strict", response.headers["set-cookie"].lower())

    def test_login_rejects_foreign_origin(self):
        self.enable_auth()
        client = TestClient(server.app)

        response = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "correct horse battery staple"},
            headers={"origin": "https://attacker.example"},
        )

        self.assertEqual(response.status_code, 403)

    def test_same_origin_public_host_is_allowed(self):
        with patch.dict(os.environ, {"GROK_REGISTER_ALLOWED_HOSTS": "public.example"}, clear=False):
            server._require_local_origin(_request("public.example", "https://public.example"))

    def test_foreign_origin_is_rejected(self):
        with self.assertRaises(HTTPException) as caught:
            server._require_local_origin(_request("public.example", "https://attacker.example"))

        self.assertEqual(caught.exception.status_code, 403)

    def test_allowed_hosts_reads_environment(self):
        with patch.dict(os.environ, {"GROK_REGISTER_ALLOWED_HOSTS": "public.example,203.0.113.10"}, clear=False):
            hosts = server._allowed_web_hosts()

        self.assertIn("public.example", hosts)
        self.assertIn("203.0.113.10", hosts)


if __name__ == "__main__":
    unittest.main()
