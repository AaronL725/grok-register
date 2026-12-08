import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import unittest
from unittest.mock import patch

import adspower_runtime as runtime
from app_config import ConfigError, validate_config_structure


class _FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def read(self, n):
        return self.payload[:n]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class AdsPowerRuntimeTests(unittest.TestCase):
    def test_selection_validation_and_legacy_defaults(self):
        cfg = validate_config_structure({})
        self.assertEqual(cfg["adspower_profile_ids"], "")
        self.assertEqual(validate_config_structure({
            "adspower_profile_limit": 2, "adspower_profile_ids": "a, b"
        })["adspower_profile_ids"], "a,b")
        for raw in ("same,same", "a,b,c", "../escape", "a; b"):
            with self.subTest(raw=raw), self.assertRaises(ConfigError):
                validate_config_structure({"adspower_profile_ids": raw})

    def test_disabled_does_not_contact_vendor(self):
        with patch.object(runtime.AdsPowerLocalApi, "opened") as check:
            with self.assertRaises(runtime.RuntimeErrorLocal):
                runtime.smoke_owned_page("profileA", {"adspower_enabled": False})
        check.assert_not_called()

    def test_api_list_discards_password_cookies_proxy_and_ws(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        response = {"code": 0, "data": {"list": [
            {"profile_id": "p1", "name": "Test", "group_name": "Group",
             "password": "SECRET", "cookie": "cookie-value", "user_proxy_config": {"password": "proxy"}},
        ], "total": 1}}
        denied = {"code": -1, "msg": "API Key mismatch. Please replace it"}
        with patch.object(client.opener, "open", side_effect=[
            _FakeResponse(denied), _FakeResponse(denied), _FakeResponse(response)
        ]) as request:
            with patch.object(runtime, "_MIN_REQUEST_INTERVAL", 0):
                value = client.profiles()
        self.assertEqual(value["profiles"], [{"profile_id": "p1", "name": "Test", "group_name": "Group"}])
        self.assertNotIn("SECRET", json.dumps(value))
        self.assertNotIn("cookie-value", json.dumps(value))
        self.assertEqual(request.call_args.args[0].get_header("Authorization"), "Bearer private")

    def test_local_port_discovery_is_lazy_and_preserves_dynamic_cli_port(self):
        with patch("adspower_runtime_process.status") as status:
            client = runtime.AdsPowerLocalApi(api_key="test-key")
            self.assertIsNone(client.port)
            status.assert_not_called()
            status.return_value = {"status": "running", "port": 20921}
            response = {"code": 0, "data": {"list": []}}
            with patch.object(client.opener, "open", return_value=_FakeResponse(response)) as opened:
                with patch.object(runtime, "_MIN_REQUEST_INTERVAL", 0):
                    client.status()
            self.assertEqual(client.port, 20921)
            self.assertIn(":20921/status", opened.call_args.args[0].full_url)

    def test_auth_denied_and_invalid_port(self):
        with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
            runtime.AdsPowerLocalApi(api_key="secret", port=99999)
        self.assertEqual(exc.exception.status, "invalid_port")
        client = runtime.AdsPowerLocalApi(api_key="", port=50325)
        with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
            client.profiles()
        self.assertEqual(exc.exception.status, "missing_credentials")

    def test_real_loopback_http_contract(self):
        observed = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_GET(self):
                observed.append((self.path, self.headers.get("Authorization")))
                payload = {"code": 0, "data": {"list": []}}
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            def do_POST(self):
                observed.append((self.path, self.headers.get("Authorization")))
                if self.headers.get("Authorization") != "Bearer only-test":
                    self.send_error(401)
                    return
                payload = {"code": 0, "data": {"list": [
                    {"profile_id": "real_id", "name": "Study", "password": "HIDDEN"}
                ], "total": 1}}
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = runtime.AdsPowerLocalApi(api_key="only-test", port=server.server_port)
            with patch.object(runtime, "_MIN_REQUEST_INTERVAL", 0), patch.object(
                runtime.secrets, "token_hex", return_value="invalid-test-only"
            ):
                self.assertEqual(client.status()["status"], "reachable")
                listed = client.profiles()
            self.assertEqual(listed["profiles"], [
                {"profile_id": "real_id", "name": "Study", "group_name": ""}
            ])
            self.assertNotIn("HIDDEN", json.dumps(listed))
            self.assertEqual(observed, [
                ("/status", "Bearer only-test"),
                ("/api/v2/browser-profile/list", None),
                ("/api/v2/browser-profile/list", "Bearer invalid-test-only"),
                ("/api/v2/browser-profile/list", "Bearer only-test"),
            ])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_catalog_blocks_runtime_accepting_no_credentials(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        with patch.object(client, "_exchange", return_value={
            "code": 0, "data": {"list": [{"name": "never-expose"}]}
        }) as exchange:
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.profiles()
        self.assertEqual(exc.exception.status, "authentication_not_enforced")
        self.assertNotIn("never-expose", str(exc.exception))
        exchange.assert_called_once_with("POST", "/api/v2/browser-profile/list",
                                         {"page": 1, "limit": 1}, None)

    def test_catalog_blocks_runtime_accepting_wrong_credentials(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        with patch.object(client, "_exchange", side_effect=[
            runtime.RuntimeErrorLocal("authentication_failed"),
            {"code": 0, "data": {"list": []}},
        ]) as exchange:
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.profiles()
        self.assertEqual(exc.exception.status, "authentication_not_enforced")
        self.assertEqual(exchange.call_count, 2)

    def test_catalog_does_not_treat_generic_error_as_authentication(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        with patch.object(client, "_exchange", return_value={
            "code": -1, "msg": "Internal error",
        }):
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.profiles()
        self.assertEqual(exc.exception.status, "authentication_unverified")

    def test_catalog_requires_positive_control_success(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        with patch.object(client, "_exchange", side_effect=[
            runtime.RuntimeErrorLocal("authentication_failed"),
            runtime.RuntimeErrorLocal("authentication_failed"),
            {"code": -1, "msg": "API Key mismatch"},
        ]):
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.profiles()
        self.assertEqual(exc.exception.status, "vendor_rejected")

    def test_owned_page_blocks_unverified_auth_before_browser_operation(self):
        client = runtime.AdsPowerLocalApi(api_key="private", port=50325)
        with patch.object(client, "require_verified_authentication", side_effect=
                          runtime.RuntimeErrorLocal("authentication_not_enforced")), patch.object(
            client, "opened"
        ) as opened, patch.object(client, "open_profile") as start:
            with self.assertRaises(runtime.RuntimeErrorLocal):
                runtime.smoke_owned_page("p1", {
                    "adspower_enabled": True, "adspower_profile_ids": "p1"
                }, api=client)
        opened.assert_not_called()
        start.assert_not_called()
        self.assertEqual(runtime.scheduler.busy(), [])

    def test_opened_profile_with_invalid_debug_address_is_closed(self):
        client = runtime.AdsPowerLocalApi(api_key="test-key", port=50325)
        calls = []
        def fake_request(method, path, body=None):
            calls.append((method, path))
            if path.endswith("/start"):
                return {"code": 0, "data": {"ws": {
                    "puppeteer": "ws://public.example/devtools/browser/abc"
                }}}
            return {"code": 0, "data": {}}
        with patch.object(client, "_request", side_effect=fake_request):
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.open_profile("p1")
        self.assertEqual(exc.exception.status, "invalid_debug_address")
        self.assertEqual(calls, [
            ("POST", "/api/v2/browser-profile/start"),
            ("POST", "/api/v2/browser-profile/stop"),
        ])

    def test_missing_debug_address_is_closed_without_masking_error(self):
        client = runtime.AdsPowerLocalApi(api_key="test-key", port=50325)
        with patch.object(client, "_request", side_effect=[
            {"code": 0, "data": {}},
            runtime.RuntimeErrorLocal("service_unavailable"),
        ]) as request:
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                client.open_profile("p1")
        self.assertEqual(exc.exception.status, "invalid_response")
        self.assertEqual(request.call_count, 2)

    def test_scheduler_exclusive_and_releases_on_failure(self):
        manager = runtime.ProfileScheduler()
        with manager.reserve("p1", ["p1"]):
            self.assertEqual(manager.busy(), ["p1"])
            with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
                with manager.reserve("p1", ["p1"]):
                    pass
            self.assertEqual(exc.exception.status, "profile_busy")
        self.assertEqual(manager.busy(), [])
        with self.assertRaises(runtime.RuntimeErrorLocal):
            with manager.reserve("other", ["p1"]):
                pass
        try:
            with manager.reserve("p1", ["p1"]):
                raise ValueError("failed")
        except ValueError:
            pass
        self.assertEqual(manager.busy(), [])

    def test_owned_page_mocked_browser_lifecycle(self):
        class FakeTab:
            html = "<h1>Authorized Test</h1>"
            def get(self, _url):
                pass
            def close(self):
                calls.append("tab.close")
        class FakeBrowser:
            def __init__(self, ws):
                calls.append("connect")
            def new_tab(self):
                return FakeTab()
        class FakeApi:
            def require_verified_authentication(self):
                pass
            def opened(self):
                return []
            def open_profile(self, _profile):
                calls.append("profile.open")
                return "ws://127.0.0.1:11111/devtools/browser/abcdef"
            def close_profile(self, _profile):
                calls.append("profile.close")
        import sys
        from types import ModuleType
        fake = ModuleType("DrissionPage")
        fake.Chromium = FakeBrowser
        calls = []
        with patch.dict(sys.modules, {"DrissionPage": fake}):
            result = runtime.smoke_owned_page("p1", {
                "adspower_enabled": True, "adspower_profile_ids": "p1"
            }, api=FakeApi())
        self.assertTrue(result["ok"])
        self.assertEqual(calls, ["profile.open", "connect", "tab.close", "profile.close"])
        self.assertEqual(runtime.scheduler.busy(), [])


if __name__ == "__main__":
    unittest.main()
