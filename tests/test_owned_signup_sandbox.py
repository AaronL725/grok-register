"""Contracts for the local signup sandbox and both browser backends."""
from contextlib import contextmanager
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch
import os
from pathlib import Path
import tempfile
from threading import Thread
import unittest

from DrissionPage.errors import ElementNotFoundError, PageDisconnectedError
from DrissionPage.items import NoneElement

from owned_signup_sandbox import SandboxState, signup_sandbox
from owned_signup_e2e import (
    SandboxFlowError, _native_sandbox_options, _required_element, run_owned_signup,
)


def request(url, fields=None):
    encoded = None if fields is None else urlencode(fields).encode("utf-8")
    try:
        with urlopen(Request(url, data=encoded), timeout=3) as response:
            return response.status, response.geturl(), response.read().decode("utf-8")
    except HTTPError as exc:
        return exc.code, exc.geturl(), exc.read().decode("utf-8")


class LoopbackSignupTests(unittest.TestCase):
    def test_complete_mock_email_verification(self):
        with signup_sandbox() as sandbox:
            parsed = urlsplit(sandbox.signup_url)
            self.assertEqual(parsed.hostname, "127.0.0.1")
            token = parse_qs(parsed.query)["token"][0]
            self.assertEqual(request(sandbox.signup_url)[0], 200)
            status, verify_url, _ = request(
                f"http://127.0.0.1:{parsed.port}/signup",
                {"token": token, "email": "example@example.test"},
            )
            self.assertEqual(status, 200)
            identifier = parse_qs(urlsplit(verify_url).query)["id"][0]
            self.assertFalse(sandbox.state.completed(identifier))
            code = sandbox.state.verification_code(identifier)
            endpoint = f"http://127.0.0.1:{parsed.port}/verify"
            for invalid in ("invalid", "１２３４５６", "验证码", "12345", "1234567"):
                with self.subTest(code=invalid):
                    status, _, _ = request(endpoint, {
                        "token": token, "id": identifier, "code": invalid,
                    })
                    self.assertEqual(status, 422)
                    self.assertFalse(sandbox.state.completed(identifier))
            status, _, html = request(endpoint, {
                "token": token, "id": identifier, "code": code,
            })
            self.assertEqual(status, 200)
            self.assertIn("signup-complete", html)
            self.assertTrue(sandbox.state.completed(identifier))
            self.assertEqual(sandbox.state.post_counts(), (1, 6))
            self.assertEqual(request(endpoint, {
                "token": token, "id": identifier, "code": code,
            })[0], 422)

    def test_rejects_non_sandbox_email_and_missing_secret(self):
        with signup_sandbox() as sandbox:
            parsed = urlsplit(sandbox.signup_url)
            token = parse_qs(parsed.query)["token"][0]
            endpoint = f"http://127.0.0.1:{parsed.port}/signup"
            self.assertEqual(request(endpoint, {
                "token": token, "email": "someone@external.com",
            })[0], 422)
            self.assertEqual(request(endpoint, {
                "email": "example@example.test",
            })[0], 404)
            self.assertEqual(request(endpoint + "?token=wrong")[0], 404)
            self.assertEqual(request(endpoint + "?" + urlencode({"token": "错误"}))[0], 404)
            self.assertEqual(request(endpoint + f"?token={token}&x=invalid")[0], 200)

    def test_state_disappears_when_server_exits(self):
        with signup_sandbox() as first:
            identifier = first.state.create("a@example.test")
            self.assertFalse(first.state.completed(identifier))
        with signup_sandbox() as second:
            with self.assertRaises(KeyError):
                second.state.verification_code(identifier)

    def test_wait_for_post_tracks_the_real_http_fixture(self):
        with signup_sandbox() as sandbox:
            parsed = urlsplit(sandbox.signup_url)
            token = parse_qs(parsed.query)["token"][0]
            worker = Thread(target=request, args=(
                f"http://127.0.0.1:{parsed.port}/signup",
                {"token": token, "email": "async@example.test"},
            ))
            worker.start()
            self.assertTrue(sandbox.state.wait_for_post("/signup", timeout=2))
            worker.join()
        self.assertFalse(SandboxState().wait_for_post("/signup", timeout=0.01))


class HttpBackedFakePage:
    """Simulates form clicks via the real local HTTP service, not a real browser."""

    def __init__(self):
        self.url = ""
        self.html = ""
        self.values = {}
        self.click_modes = []

    def get(self, url):
        self._receive(request(url))

    def _receive(self, response):
        status, url, html = response
        if status >= 400:
            raise RuntimeError("sandbox_http_error")
        self.url = url
        self.html = html

    def ele(self, selector, timeout=10):
        expected = {
            "css:input[name=email]": "name='email'",
            "css:#submit-registration": "id='submit-registration'",
            "css:input[name=code]": "name='code'",
            "css:#confirm-registration": "id='confirm-registration'",
            "css:#signup-complete": "id='signup-complete'",
        }
        return FakeElement(self, selector) if expected[selector] in self.html else None


class FakeElement:
    def __init__(self, page, selector):
        self.page = page
        self.selector = selector

    def input(self, value):
        self.page.values[self.selector] = value

    def click(self, by_js=False):
        self.page.click_modes.append(by_js)
        parsed = urlsplit(self.page.url)
        params = parse_qs(parsed.query)
        fields = {"token": params["token"][0]}
        origin = f"http://127.0.0.1:{parsed.port}"
        if self.selector == "css:#submit-registration":
            fields["email"] = self.page.values["css:input[name=email]"]
            self.page._receive(request(origin + "/signup", fields))
        elif self.selector == "css:#confirm-registration":
            fields["id"] = params["id"][0]
            fields["code"] = self.page.values["css:input[name=code]"]
            self.page._receive(request(origin + "/verify", fields))
        else:
            raise AssertionError("unexpected click")


class DualBrowserContractTests(unittest.TestCase):
    def test_native_and_adspower_use_identical_sandbox_sequence(self):
        calls = []
        page = HttpBackedFakePage()

        @contextmanager
        def fake_native(options):
            calls.append(("open_native", options))
            try:
                yield type("Session", (), {"page": page, "backend": "chromium"})()
            finally:
                calls.append(("close_native", None))

        @contextmanager
        def fake_adspower(profile_id, config):
            self.assertEqual(profile_id, "manual-test-profile")
            self.assertEqual(config, {"sandbox": True})
            calls.append(("open_adspower", profile_id))
            try:
                yield type("Session", (), {"page": page, "backend": "adspower"})()
            finally:
                calls.append(("close_adspower", None))

        with patch("owned_signup_e2e.local_browser_session", fake_native), \
             patch("owned_signup_e2e.managed_browser_session", fake_adspower):
            native = run_owned_signup("chromium", options="native-test-options")
            managed = run_owned_signup("adspower", profile_id="manual-test-profile",
                                       config={"sandbox": True})
        self.assertEqual(native["target"], "loopback_signup_sandbox")
        self.assertEqual(managed["target"], native["target"])
        self.assertTrue(native["simulated"] and managed["simulated"])
        self.assertEqual([item[0] for item in calls], [
            "open_native", "close_native", "open_adspower", "close_adspower",
        ])
        self.assertEqual(page.click_modes, [False, False, True, True])

    def test_browser_error_closes_context(self):
        events = []

        class BrokenPage:
            def get(self, url):
                self.url = url

            def ele(self, selector, timeout=10):
                return None

        @contextmanager
        def fake_native(_options):
            try:
                yield type("Session", (), {"page": BrokenPage()})()
            finally:
                events.append("closed")

        with patch("owned_signup_e2e.local_browser_session", fake_native):
            with self.assertRaises(SandboxFlowError):
                run_owned_signup("chromium", options="native-test-options")
        self.assertEqual(events, ["closed"])

    def test_actual_drission_missing_element_contract(self):
        page = Mock()
        page.ele.return_value = NoneElement()
        with self.assertRaisesRegex(SandboxFlowError, "sandbox_page_contract_failed"):
            _required_element(page, "css:#missing")
        page.ele.side_effect = ElementNotFoundError()
        with self.assertRaisesRegex(SandboxFlowError, "sandbox_page_contract_failed"):
            _required_element(page, "css:#missing")

    def test_browser_disconnect_is_normalized_after_context_cleanup(self):
        events = []
        page = Mock()
        page.get.side_effect = PageDisconnectedError()

        @contextmanager
        def session(_options):
            try:
                yield type("Session", (), {"page": page})()
            finally:
                events.append("closed")

        with patch("owned_signup_e2e.local_browser_session", session):
            with self.assertRaisesRegex(SandboxFlowError, "sandbox_browser_failed") as error:
                run_owned_signup("chromium", options="native-test-options")
        self.assertIsInstance(error.exception.__cause__, PageDisconnectedError)
        self.assertEqual(error.exception.status, "sandbox_browser_failed")
        self.assertEqual(error.exception.stage, "signup_navigation")
        self.assertEqual(events, ["closed"])

    def test_failed_navigation_reports_stage_and_closes_context(self):
        events = []
        page = Mock()
        page.get.return_value = False

        @contextmanager
        def session(_options):
            try:
                yield type("Session", (), {"page": page})()
            finally:
                events.append("closed")

        with patch("owned_signup_e2e.local_browser_session", session):
            with self.assertRaises(SandboxFlowError) as error:
                run_owned_signup("chromium", options="native-test-options")
        self.assertEqual(error.exception.status, "sandbox_navigation_failed")
        self.assertEqual(error.exception.stage, "signup_navigation")
        page.ele.assert_not_called()
        self.assertEqual(events, ["closed"])

    def test_sandbox_click_timeout_preserves_local_http_evidence(self):
        class TimedOutPage(HttpBackedFakePage):
            def ele(self, selector, timeout=10):
                element = super().ele(selector, timeout)
                if selector == "css:#submit-registration":
                    original = element.click

                    def click(by_js=False):
                        if self.send_post:
                            original()
                        raise TimeoutError("test-only timeout")

                    element.click = click
                return element

        for sent in (False, True):
            with self.subTest(post_sent=sent):
                page = TimedOutPage()
                page.send_post = sent
                events = []

                @contextmanager
                def session(_options):
                    try:
                        yield type("Session", (), {"page": page})()
                    finally:
                        events.append("closed")

                with patch("owned_signup_e2e.local_browser_session", session):
                    with self.assertRaisesRegex(SandboxFlowError, "sandbox_timeout") as error:
                        run_owned_signup("chromium", options="test")
                self.assertEqual(error.exception.stage, "signup_submit")
                self.assertEqual(error.exception.post_counts, (int(sent), 0))
                self.assertIsInstance(error.exception.__cause__, TimeoutError)
                self.assertEqual(events, ["closed"])

    def test_native_options_use_explicit_deployment_browser_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chromium"
            path.touch()
            with patch.dict(os.environ, {"CHROME_PATH": str(path)}):
                options = _native_sandbox_options()
            self.assertEqual(options.browser_path, str(path))
            self.assertTrue(options.is_headless)

    def test_rejects_unselected_profile_and_unknown_backend(self):
        with self.assertRaisesRegex(ValueError, "selected_existing_profile_required"):
            run_owned_signup("adspower")
        with self.assertRaisesRegex(ValueError, "invalid_browser_backend"):
            run_owned_signup("other")
        with self.assertRaisesRegex(ValueError, "profile_id_only_for_adspower"):
            run_owned_signup("chromium", options="test", profile_id="not-allowed")


if __name__ == "__main__":
    unittest.main()
