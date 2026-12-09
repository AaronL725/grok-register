from contextlib import contextmanager
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import adspower_registration as registration
import adspower_runtime_process as runtime
from app_config import ConfigError, validate_run_requirements
from registration_flow import FATAL, STAGE_BROWSER_START, registration_retry_disposition


class _FakeCookies:
    def __init__(self):
        self.clears = 0

    def clear(self):
        self.clears += 1


class _FakeTab:
    def __init__(self):
        self.cdp = []

    def run_cdp(self, command, **kwargs):
        self.cdp.append((command, kwargs))


class _FakeBrowser:
    def __init__(self):
        self.tabs = [_FakeTab()]
        self.set = SimpleNamespace(cookies=_FakeCookies())
        self.cookie_items = [
            {"name": "sso", "domain": ".x.ai", "path": "/"},
            {"name": "cf_clearance", "domain": ".grok.com", "path": "/"},
            {"name": "unrelated", "domain": ".example.com", "path": "/"},
        ]
        self.quit_calls = 0

    def get_tabs(self):
        return self.tabs

    def new_tab(self):
        tab = _FakeTab()
        self.tabs.append(tab)
        return tab

    def cookies(self, all_info=False):
        return list(self.cookie_items)

    def quit(self, **_kwargs):
        self.quit_calls += 1


class RegistrationProfileSchedulerTests(unittest.TestCase):
    def test_round_robin_selection(self):
        scheduler = registration.RegistrationProfileScheduler()
        with scheduler.reserve(["p1", "p2"], 1) as first:
            self.assertEqual(first, "p1")
        with scheduler.reserve(["p1", "p2"], 1) as second:
            self.assertEqual(second, "p2")
        with scheduler.reserve(["p1", "p2"], 1) as third:
            self.assertEqual(third, "p1")
        self.assertEqual(scheduler.busy(), [])

    def test_cancellation_releases_waiting_scheduler(self):
        scheduler = registration.RegistrationProfileScheduler()
        cancel = threading.Event()
        result = []

        def wait_for_profile():
            try:
                with scheduler.reserve(["p1"], 1, cancel_callback=cancel.is_set):
                    result.append("unexpected")
            except registration.RegistrationProfileError as exc:
                result.append(exc.status)

        with scheduler.reserve(["p1"], 1):
            worker = threading.Thread(target=wait_for_profile)
            worker.start()
            cancel.set()
            worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result, ["profile_schedule_cancelled"])


class RegistrationProfileBridgeTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "adspower_enabled": True,
            "adspower_managed_cli_registration": True,
            "adspower_profile_ids": "p1,p2",
            "adspower_active_limit": 1,
        }

    def test_opens_and_closes_through_cli_owner_without_deleting_profile(self):
        events = []
        browsers = {"p1": _FakeBrowser(), "p2": _FakeBrowser()}

        @contextmanager
        def managed_browser(profile_id, _config):
            events.append(("open", profile_id))
            try:
                yield browsers[profile_id]
            finally:
                events.append(("close", profile_id))

        scheduler = registration.RegistrationProfileScheduler()
        with patch.object(registration, "scheduler", scheduler), patch(
            "adspower_runtime_process.registration_managed_browser",
            side_effect=managed_browser,
        ):
            first = registration.open_registration_browser(self.config)
            self.assertEqual(first.profile_id, "p1")
            first.close()
            second = registration.open_registration_browser(self.config)
            self.assertEqual(second.profile_id, "p2")
            second.close()

        self.assertEqual(events, [("open", "p1"), ("close", "p1"),
                                  ("open", "p2"), ("close", "p2")])
        for browser in browsers.values():
            self.assertEqual(browser.quit_calls, 0)
            self.assertEqual(browser.set.cookies.clears, 0)
            delete_names = [
                item[1]["name"] for item in browser.tabs[0].cdp
                if item[0] == "Network.deleteCookies"
            ]
            self.assertNotIn("unrelated", delete_names)
            self.assertEqual(len(delete_names), 4)

    def test_skips_an_externally_open_profile(self):
        from contextlib import contextmanager

        @contextmanager
        def managed_browser(profile_id, _config):
            if profile_id == "p1":
                raise runtime.ProcessError("profile_already_open")
            yield _FakeBrowser()

        scheduler = registration.RegistrationProfileScheduler()
        messages = []
        with patch.object(registration, "scheduler", scheduler), patch(
            "adspower_runtime_process.registration_managed_browser",
            side_effect=managed_browser,
        ):
            session = registration.open_registration_browser(
                self.config, log_callback=messages.append
            )
            self.assertEqual(session.profile_id, "p2")
            session.close()
        self.assertTrue(any("p1" in message for message in messages))

    def test_reservation_remains_held_until_session_close(self):
        @contextmanager
        def managed_browser(_profile_id, _config):
            yield _FakeBrowser()

        scheduler = registration.RegistrationProfileScheduler()
        second = []
        with patch.object(registration, "scheduler", scheduler), patch(
            "adspower_runtime_process.registration_managed_browser",
            side_effect=managed_browser,
        ):
            first_session = registration.open_registration_browser(self.config)
            worker = threading.Thread(
                target=lambda: second.append(registration.open_registration_browser(self.config))
            )
            worker.start()
            worker.join(timeout=0.15)
            self.assertTrue(worker.is_alive())
            first_session.close()
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
            second[0].close()
        self.assertEqual(scheduler.busy(), [])

    def test_cleanup_failure_is_sticky_and_visible(self):
        from contextlib import contextmanager

        @contextmanager
        def managed_browser(_profile_id, _config):
            yield _FakeBrowser()
            raise runtime.ProcessError("browser_cleanup_failed")

        scheduler = registration.RegistrationProfileScheduler()
        with patch.object(registration, "scheduler", scheduler), patch(
            "adspower_runtime_process.registration_managed_browser",
            side_effect=managed_browser,
        ):
            session = registration.open_registration_browser(self.config)
            with self.assertRaises(registration.RegistrationProfileError) as failure:
                session.close()
            self.assertEqual(failure.exception.status, "browser_cleanup_failed")
            with self.assertRaises(registration.RegistrationProfileError):
                session.close()

    def test_initial_state_cleanup_failure_closes_profile_before_registration(self):
        events = []
        browser = _FakeBrowser()
        browser.get_tabs = Mock(side_effect=RuntimeError("cdp unavailable"))

        @contextmanager
        def managed_browser(_profile_id, _config):
            try:
                yield browser
            finally:
                events.append("closed")

        scheduler = registration.RegistrationProfileScheduler()
        with patch.object(registration, "scheduler", scheduler), patch(
            "adspower_runtime_process.registration_managed_browser",
            side_effect=managed_browser,
        ):
            with self.assertRaises(registration.RegistrationProfileError) as failure:
                registration.open_registration_browser(self.config)
        self.assertEqual(failure.exception.status, "browser_page_unverified")
        self.assertEqual(events, ["closed"])
        self.assertEqual(scheduler.busy(), [])


class RegistrationProfileConfigTests(unittest.TestCase):
    def test_registration_requires_selection_and_direct_network_mode(self):
        base = {
            "adspower_enabled": True,
            "adspower_managed_cli_registration": True,
            "adspower_profile_ids": "p1",
            "proxy_mode": "direct",
        }
        validated = validate_run_requirements(base)
        self.assertTrue(validated["adspower_managed_cli_registration"])
        with self.assertRaises(ConfigError):
            validate_run_requirements({**base, "adspower_profile_ids": ""})
        with self.assertRaises(ConfigError):
            validate_run_requirements({**base, "adspower_enabled": False})
        with self.assertRaises(ConfigError):
            validate_run_requirements({**base, "proxy_mode": "pool"})

    def test_registration_profile_errors_are_fatal_for_the_batch(self):
        error = registration.RegistrationProfileError("profile_capacity_unavailable")
        self.assertEqual(registration_retry_disposition(STAGE_BROWSER_START, error), FATAL)

    def test_runtime_validation_fails_closed_off_linux_managed_runtime(self):
        config = validate_run_requirements({
            "adspower_enabled": True,
            "adspower_managed_cli_registration": True,
            "adspower_profile_ids": "p1",
            "proxy_mode": "direct",
        })
        with patch.object(registration.os, "name", "nt"):
            with self.assertRaises(registration.RegistrationProfileError) as failure:
                registration.validate_runtime(config)
        self.assertEqual(failure.exception.status, "managed_cli_platform_unavailable")


class RegistrationBrowserLifecycleTests(unittest.TestCase):
    def test_ads_power_backend_uses_session_and_never_quits_saved_profile(self):
        from registration_browser import stop_browser, start_browser
        import registration_browser

        remote_browser = _FakeBrowser()
        remote_page = remote_browser.tabs[0]
        session = Mock(profile_id="p1", browser=remote_browser)
        messages = []
        config = {
            "adspower_enabled": True,
            "adspower_managed_cli_registration": True,
            "adspower_profile_ids": "p1",
            "adspower_active_limit": 1,
        }
        with patch.object(registration_browser, "config", config, create=True), patch.object(
            registration_browser, "raise_if_cancelled", return_value=None, create=True
        ), patch.object(
            registration_browser, "stop_browser_proxy_bridge", return_value=None
        ), patch(
            "adspower_registration.open_registration_browser", return_value=session
        ):
            browser, page = start_browser(log_callback=messages.append)
            self.assertIs(browser, remote_browser)
            self.assertIs(page, remote_page)
            stop_browser(log_callback=messages.append)

        session.close.assert_called_once_with()
        self.assertEqual(remote_browser.quit_calls, 0)
        self.assertIn("[*] 注册浏览器后端: AdsPower 指纹环境", messages)

    def test_stale_profile_cleanup_blocks_a_second_browser(self):
        import registration_browser

        stale = Mock()
        stale.close.side_effect = registration.RegistrationProfileError(
            "browser_cleanup_failed"
        )
        config = {
            "adspower_enabled": True,
            "adspower_managed_cli_registration": True,
            "adspower_profile_ids": "p1",
            "adspower_active_limit": 1,
        }
        with patch.object(registration_browser, "config", config, create=True), patch.object(
            registration_browser, "registration_profile_session", stale
        ), patch(
            "adspower_registration.open_registration_browser"
        ) as open_browser:
            with self.assertRaises(registration.RegistrationProfileError):
                registration_browser.start_browser()
        open_browser.assert_not_called()


class ConcurrentManagedProfileTests(unittest.TestCase):
    def test_two_profile_sessions_can_run_concurrently(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            home.chmod(0o700)
            active = set()
            state_lock = threading.Lock()

            def cli(command, timeout=15, args=()):
                if command == "get-browser-active":
                    with state_lock:
                        value = "Active" if args[0] in active else "Inactive"
                    return json.dumps({"status": value})
                if command == "open-browser":
                    profile = json.loads(args[0])["profile_id"]
                    with state_lock:
                        active.add(profile)
                    return json.dumps({"ws": {"puppeteer":
                        "ws://127.0.0.1:63000/devtools/browser/abcd"}})
                if command == "close-browser":
                    with state_lock:
                        active.discard(args[0])
                    return "Done"
                raise AssertionError(command)

            config = {
                "adspower_enabled": True,
                "adspower_managed_cli_owned_page": True,
                "adspower_profile_ids": "p1,p2",
                "adspower_active_limit": 2,
            }
            barrier = threading.Barrier(2)
            errors = []

            def run(profile_id):
                try:
                    with runtime.temporary_managed_browser(profile_id, config):
                        barrier.wait(timeout=3)
                except Exception as exc:
                    errors.append(exc)

            with patch.object(runtime, "runtime_home", return_value=home), patch.object(
                runtime, "_verified_managed_cli", return_value=50325
            ), patch.object(runtime, "_owned_vendor_pid", return_value=os.getpid()), patch.object(
                runtime, "_cli", side_effect=cli
            ), patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(
                Chromium=Mock(return_value=Mock())
            )}):
                threads = [threading.Thread(target=run, args=(profile,))
                           for profile in ("p1", "p2")]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=5)

            self.assertEqual(errors, [])
            self.assertTrue(all(not thread.is_alive() for thread in threads))
            self.assertEqual(active, set())


if __name__ == "__main__":
    unittest.main()
