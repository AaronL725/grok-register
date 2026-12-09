"""The DrissionPage page contract is shared; lifecycle ownership is not."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import unittest

from owned_browser_session import local_browser_session, managed_browser_session


class BrowserSessionContractTests(unittest.TestCase):
    def test_native_browser_owns_temporary_profile(self):
        calls = []
        tab = Mock()
        tab.close.side_effect = lambda: calls.append("tab.close")
        browser = Mock()
        browser.new_tab.return_value = tab
        browser.quit.side_effect = lambda **kwargs: calls.append(("quit", kwargs))
        factory = Mock(return_value=browser)

        with patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(Chromium=factory)}):
            with local_browser_session("native-options") as session:
                self.assertEqual(session.backend, "chromium")
                self.assertIs(session.browser, browser)
                self.assertIs(session.page, tab)
                self.assertEqual(calls, [])
        factory.assert_called_once_with("native-options")
        self.assertEqual(calls, ["tab.close", ("quit", {"del_data": True})])

    def test_native_browser_cleans_up_after_page_exception(self):
        browser = Mock()
        browser.new_tab.return_value = Mock()
        with patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(
            Chromium=Mock(return_value=browser)
        )}):
            with self.assertRaisesRegex(ValueError, "test-failure"):
                with local_browser_session("options"):
                    raise ValueError("test-failure")
        browser.new_tab.return_value.close.assert_called_once()
        browser.quit.assert_called_once_with(del_data=True)

    def test_ads_power_never_quits_or_deletes_saved_profile(self):
        events = []
        profile_id = "selected-existing-profile"
        config = {"adspower_enabled": True, "adspower_managed_cli_owned_page": True}
        tab = Mock()
        tab.close.side_effect = lambda: events.append("tab.close")
        browser = Mock()
        browser.new_tab.return_value = tab

        @contextmanager
        def verified_cli_browser(identifier, settings):
            self.assertEqual(identifier, profile_id)
            self.assertIs(settings, config)
            events.append("cli.open")
            try:
                yield browser
            finally:
                events.append("cli.close")

        with patch("adspower_runtime_process.temporary_managed_browser",
                   side_effect=verified_cli_browser):
            with managed_browser_session(profile_id, config) as session:
                self.assertEqual(session.backend, "adspower")
                self.assertIs(session.browser, browser)
                self.assertIs(session.page, tab)
                self.assertEqual(events, ["cli.open"])
        self.assertEqual(events, ["cli.open", "tab.close", "cli.close"])
        browser.quit.assert_not_called()
        browser.new_tab.assert_called_once_with()

    def test_ads_power_closes_cli_even_when_tab_creation_fails(self):
        events = []
        browser = Mock()
        browser.new_tab.side_effect = RuntimeError("no new tab")

        @contextmanager
        def cli_browser(*args):
            events.append("cli.open")
            try:
                yield browser
            finally:
                events.append("cli.close")

        with patch("adspower_runtime_process.temporary_managed_browser",
                   side_effect=cli_browser):
            with self.assertRaisesRegex(RuntimeError, "no new tab"):
                with managed_browser_session("selected", {}):
                    pass
        self.assertEqual(events, ["cli.open", "cli.close"])
        browser.quit.assert_not_called()

    def test_ads_power_also_closes_on_caller_error(self):
        browser = Mock()
        browser.new_tab.return_value = Mock()
        closed = []

        @contextmanager
        def cli_browser(*args):
            try:
                yield browser
            finally:
                closed.append(True)

        with patch("adspower_runtime_process.temporary_managed_browser",
                   side_effect=cli_browser):
            with self.assertRaisesRegex(ValueError, "caller-error"):
                with managed_browser_session("selected", {}):
                    raise ValueError("caller-error")
        self.assertEqual(closed, [True])
        browser.new_tab.return_value.close.assert_called_once()
        browser.quit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
