import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import adspower_container_live as live


class ContainerLiveAcceptanceTests(unittest.TestCase):
    def prerequisites(self):
        # Simulate a private, same-user Docker home without requiring Docker
        # or an actual vendor account in the regular unit test suite.
        home = Mock()
        home.is_symlink.return_value = False
        home.is_dir.return_value = True
        home.stat.return_value = SimpleNamespace(st_uid=10001)
        return [
            patch.object(live.os, "getuid", return_value=10001),
            patch.object(live.Path, "home", return_value=home),
            patch.object(live.shutil, "which", return_value="/usr/local/bin/node"),
        ]

    def test_valid_container_acceptance_verifies_scoped_and_persistent_sessions(self):
        profile = "authorized-test-profile"
        opened = {"profiles": [profile], "count": 1}
        closed = {"profiles": [], "count": 0}
        env = {"ADS_ACCEPTANCE_PROFILE_ID": profile,
               "ADS_ACCEPTANCE_KERNEL_VERSION": "157",
               "ADS_API_KEY": "test-only"}
        from contextlib import ExitStack
        with ExitStack() as stack:
            for scope in self.prerequisites():
                stack.enter_context(scope)
            stack.enter_context(patch.dict(os.environ, env))
            stack.enter_context(patch.object(live, "install_confirmed",
                return_value={"version": "2.1.7", "installed": True}))
            start = stack.enter_context(patch.object(live, "start_confirmed",
                return_value={"status": "running"}))
            kernel = stack.enter_context(patch.object(live, "install_chrome_kernel_confirmed",
                return_value={"installed": True}))
            smoke = stack.enter_context(patch.object(live, "smoke_owned_page_via_managed_cli",
                return_value={"ok": True, "access_model": "managed_cli_local_process"}))
            signup = stack.enter_context(patch("owned_signup_e2e.run_owned_signup",
                return_value={"ok": True, "backend": "adspower",
                              "target": "loopback_signup_sandbox", "simulated": True}))
            open_profile = stack.enter_context(patch.object(live, "start_managed_profile",
                return_value={"status": "running"}))
            listing = stack.enter_context(patch.object(live, "list_managed_sessions",
                side_effect=[opened, opened, closed]))
            close_profile = stack.enter_context(patch.object(live, "stop_managed_profile"))
            shutdown = stack.enter_context(patch.object(live, "stop_confirmed"))
            live.run_once()
        start.assert_called_once()
        kernel.assert_called_once_with("157")
        self.assertEqual(smoke.call_args.args[0], profile)
        signup.assert_called_once_with("adspower", profile_id=profile, config=smoke.call_args.args[1])
        self.assertEqual(open_profile.call_args.args[0], profile)
        self.assertEqual(listing.call_count, 3)
        close_profile.assert_called_once()
        shutdown.assert_called_once()

    def test_invalid_profile_never_installs_official_cli(self):
        with patch.dict(os.environ, {
            "ADS_ACCEPTANCE_PROFILE_ID": "../unsafe",
            "ADS_ACCEPTANCE_KERNEL_VERSION": "157",
            "ADS_API_KEY": "test-only",
        }), patch.object(live, "install_confirmed") as install:
            with self.assertRaises(live.ContainerAcceptanceError):
                live.run_once()
        install.assert_not_called()

    def test_cleanup_attempted_when_kernel_install_fails(self):
        from contextlib import ExitStack
        with ExitStack() as stack:
            for scope in self.prerequisites():
                stack.enter_context(scope)
            stack.enter_context(patch.dict(os.environ, {
                "ADS_ACCEPTANCE_PROFILE_ID": "authorized-test-profile",
                "ADS_ACCEPTANCE_KERNEL_VERSION": "157",
                "ADS_API_KEY": "test-only",
            }))
            stack.enter_context(patch.object(live, "install_confirmed",
                return_value={"version": "2.1.7", "installed": True}))
            stack.enter_context(patch.object(live, "start_confirmed",
                return_value={"status": "running"}))
            stack.enter_context(patch.object(live, "install_chrome_kernel_confirmed",
                side_effect=live.ContainerAcceptanceError("kernel_failed")))
            stop = stack.enter_context(patch.object(live, "stop_confirmed"))
            with self.assertRaises(live.ContainerAcceptanceError):
                live.run_once()
        stop.assert_called_once()

    def test_sandbox_error_code_survives_live_report(self):
        from owned_signup_e2e import SandboxFlowError
        with patch.dict(os.environ, {"ADS_ACCEPTANCE_RUN_CONTAINER": "true"}), patch.object(
            live, "run_once", side_effect=SandboxFlowError(
                "sandbox_navigation_failed", "signup_navigation")
        ), patch("builtins.print") as output:
            self.assertEqual(live.main(), 1)
        self.assertEqual(output.call_args.args[0],
                         "Container live acceptance: FAILED (sandbox_navigation_failed)")

    def test_exception_chain_reports_types_without_messages(self):
        try:
            try:
                raise ValueError("private-token-in-original-error")
            except ValueError as exc:
                raise RuntimeError("private-profile-in-cleanup-error") from exc
        except RuntimeError as exc:
            with patch("builtins.print") as output:
                live._report_exception_chain(exc)
        messages = [call.args[0] for call in output.call_args_list]
        self.assertEqual(messages, [
            "Acceptance exception: RuntimeError",
            "Acceptance exception: ValueError",
        ])

    def test_errors_never_print_key_or_profile(self):
        with patch.dict(os.environ, {"ADS_ACCEPTANCE_RUN_CONTAINER": "true"}), patch.object(
            live, "run_once", side_effect=RuntimeError("private-key:real-profile-id")
        ), patch("builtins.print") as output:
            self.assertEqual(live.main(), 1)
        self.assertEqual(output.call_args.args[0],
                         "Container live acceptance: FAILED (container_acceptance_failed)")
        self.assertRegex(output.call_args_list[0].args[0],
                         r"^Acceptance exception: RuntimeError at adspower_container_live\.py:[0-9]+$")
        self.assertNotIn("private-key:real-profile-id", str(output.call_args_list))


if __name__ == "__main__":
    unittest.main()
