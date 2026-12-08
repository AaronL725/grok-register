import json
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
        with patch.object(client.opener, "open", return_value=_FakeResponse(response)) as request:
            with patch.object(runtime, "_MIN_REQUEST_INTERVAL", 0):
                value = client.profiles()
        self.assertEqual(value["profiles"], [{"profile_id": "p1", "name": "Test", "group_name": "Group"}])
        self.assertNotIn("SECRET", json.dumps(value))
        self.assertNotIn("cookie-value", json.dumps(value))
        self.assertEqual(request.call_args.args[0].get_header("Authorization"), "Bearer private")

    def test_auth_denied_and_invalid_port(self):
        with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
            runtime.AdsPowerLocalApi(api_key="secret", port=99999)
        self.assertEqual(exc.exception.status, "invalid_port")
        client = runtime.AdsPowerLocalApi(api_key="", port=50325)
        with self.assertRaises(runtime.RuntimeErrorLocal) as exc:
            client.profiles()
        self.assertEqual(exc.exception.status, "missing_credentials")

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
