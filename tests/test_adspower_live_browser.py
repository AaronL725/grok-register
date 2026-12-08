import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import adspower_live_browser as live


class BrowserLiveAcceptanceTests(unittest.TestCase):
    def test_success_starts_selected_profile_verifies_cdp_and_closes(self):
        calls = []
        pages = []
        def invoke(command, params=None, timeout=45):
            calls.append((command, params))
            if command == "get-browser-list":
                return '{"list":[{"profile_id":"owned1"}]}'
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://127.0.0.1:63200/devtools/browser/abc-123"}}'
            if command == "close-browser":
                return '{"ok":true}'
            raise AssertionError(command)
        live.run_smoke("owned1", invoke=invoke,
                       check_page=pages.append, pause=lambda _: None)
        self.assertEqual([c[0] for c in calls], [
            "get-browser-list", "get-browser-active", "open-browser",
            "close-browser", "get-browser-active",
        ])
        self.assertEqual(pages, ["ws://127.0.0.1:63200/devtools/browser/abc-123"])
        self.assertEqual(calls[0][1]["profile_id"], ["owned1"])
        self.assertEqual(calls[2][1]["headless"], "1")
        self.assertEqual(calls[3][1], "owned1")

    def test_refuses_unauthorized_or_missing_id(self):
        invoke = Mock()
        for ident in ("", "../other", "a" * 65, "invalid space"):
            with self.subTest(ident=ident), self.assertRaises(live.BrowserSmokeError):
                live.run_smoke(ident, invoke=invoke, pause=lambda _: None)
        invoke.assert_not_called()

    def test_refuses_profile_not_in_authorized_catalog(self):
        invoke = Mock(return_value='{"list":[]}')
        with self.assertRaises(live.BrowserSmokeError) as exc:
            live.run_smoke("owned1", invoke=invoke, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "profile_not_found")
        self.assertEqual(invoke.call_count, 1)

    def test_refuses_to_interfere_with_existing_browser(self):
        calls = []
        def invoke(command, params=None, timeout=45):
            calls.append(command)
            if command == "get-browser-list":
                return '{"list":[{"profile_id":"owned1"}]}'
            return '{"status":"Active"}'
        with self.assertRaises(live.BrowserSmokeError) as exc:
            live.run_smoke("owned1", invoke=invoke, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "profile_already_open")
        self.assertEqual(calls, ["get-browser-list", "get-browser-active"])

    def test_invalid_cdp_address_always_closes_profile(self):
        calls = []
        def invoke(command, params=None, timeout=45):
            calls.append(command)
            if command == "get-browser-list":
                return '{"list":[{"profile_id":"owned1"}]}'
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://192.0.2.1:9999/devtools/browser/abc"}}'
            return '{"ok":true}'
        with self.assertRaises(live.BrowserSmokeError) as exc:
            live.run_smoke("owned1", invoke=invoke, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "invalid_or_nonlocal_cdp")
        self.assertEqual(calls[-2:], ["close-browser", "get-browser-active"])

    def test_cleanup_is_mandatory(self):
        def invoke(command, params=None, timeout=45):
            if command == "get-browser-list":
                return '{"list":[{"profile_id":"owned1"}]}'
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://127.0.0.1:63200/devtools/browser/abc"}}'
            if command == "close-browser":
                raise live.BrowserSmokeError("vendor_command_failed")
            raise AssertionError(command)
        with self.assertRaises(live.BrowserSmokeError) as exc:
            live.run_smoke("owned1", invoke=invoke,
                           check_page=lambda _: None, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "profile_cleanup_unverified")

    def test_kernel_download_requires_explicit_version(self):
        invoke = Mock()
        with self.assertRaises(live.BrowserSmokeError) as exc:
            live.run_smoke("owned1", install_kernel=True,
                           invoke=invoke, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "kernel_version_required")
        invoke.assert_not_called()

    def test_kernel_download_requires_final_completed_status(self):
        def completing(command, params=None, timeout=45):
            self.assertEqual(params, {"kernel_type": "Chrome", "kernel_version": "157"})
            return ('Kernel progress: 30% [downloading]\\n{"status":"downloading"}'
                    '\\nKernel progress: 100% [completed]\\n{"status":"completed"}')
        live._download_kernel("157", invoke=completing)
        with self.assertRaises(live.BrowserSmokeError):
            live._download_kernel("invalid;cat", invoke=completing)
        with self.assertRaises(live.BrowserSmokeError):
            live._download_kernel("157", invoke=lambda *a, **k: '{"status":"installing"}')

    def test_cli_uses_argv_not_shell_and_hides_output(self):
        result = SimpleNamespace(returncode=0, stdout='{"status":"Inactive"}',
                                 stderr="private")
        with patch.object(live.subprocess, "run", return_value=result) as run:
            self.assertEqual(live._cli("get-browser-active", "owned1"),
                             '{"status":"Inactive"}')
        args = run.call_args.args[0]
        self.assertEqual(args, ["ads", "get-browser-active", "owned1"])
        self.assertFalse(run.call_args.kwargs.get("shell", False))
        self.assertNotIn("private", str(args))


if __name__ == "__main__":
    unittest.main()
