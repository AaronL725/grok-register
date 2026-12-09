import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from app_config import ConfigError, validate_config_structure
import adspower_sessions as sessions
import adspower_runtime_process as runtime


class ManagedSessionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.home.chmod(0o700)
        self.config = {
            "adspower_enabled": True, "adspower_managed_cli_sessions": True,
            "adspower_profile_ids": "p1,p2", "adspower_active_limit": 1,
        }
        self.active = set()
        self.commands = []
        self.pid = 1234

        def cli(command, timeout=15, args=()):
            self.commands.append((command, args))
            if command == "get-browser-active":
                return json.dumps({"status": "Active" if args[0] in self.active else "Inactive"})
            if command == "open-browser":
                profile = json.loads(args[0])["profile_id"]
                self.active.add(profile)
                return '{"ws":{"puppeteer":"ws://127.0.0.1:62001/devtools/browser/abc-123"}}'
            if command == "close-browser":
                self.active.remove(args[0])
                return "Done"
            raise AssertionError(command)

        self.cli = Mock(side_effect=cli)
        patches = [
            patch.object(runtime, "runtime_home", return_value=self.home),
            patch.object(runtime, "_verified_managed_cli", return_value=50327),
            patch.object(runtime, "_owned_vendor_pid", side_effect=lambda: self.pid),
            patch.object(runtime, "_cli", self.cli),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_manual_start_list_close_are_real_cli_operations(self):
        first = sessions.start_managed_profile("p1", self.config)
        self.assertEqual(first["status"], "running")
        self.assertIsNone(first["authenticated"])
        self.assertNotIn("ws", first)
        self.assertEqual(self.active, {"p1"})
        result = sessions.list_managed_sessions(self.config)
        self.assertEqual(result["profiles"], ["p1"])
        self.assertEqual(result["capacity"], 1)
        self.assertEqual(result["access_model"], "managed_cli_local_process")
        state = self.home / "managed-profiles.json"
        self.assertEqual(state.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("62001", state.read_text())
        stopped = sessions.stop_managed_profile("p1", self.config)
        self.assertEqual(stopped["status"], "stopped")
        self.assertEqual(self.active, set())
        self.assertEqual(sessions.list_managed_sessions(self.config)["count"], 0)
        names = [c[0] for c in self.commands]
        self.assertIn("open-browser", names)
        self.assertIn("close-browser", names)

    def test_capacity_blocks_second_profile_until_first_closes(self):
        sessions.start_managed_profile("p1", self.config)
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("p2", self.config)
        self.assertEqual(failure.exception.status, "managed_profile_capacity_reached")
        self.assertEqual(self.active, {"p1"})
        sessions.stop_managed_profile("p1", self.config)
        sessions.start_managed_profile("p2", self.config)
        self.assertEqual(self.active, {"p2"})

    def test_never_takes_over_preexisting_or_untracked_profile(self):
        self.active.add("p1")
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("p1", self.config)
        self.assertEqual(failure.exception.status, "profile_already_open")
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.stop_managed_profile("p1", self.config)
        self.assertEqual(failure.exception.status, "profile_not_managed")
        self.assertEqual(self.active, {"p1"})
        self.assertNotIn("close-browser", [x[0] for x in self.commands])

    def test_selected_ids_and_feature_flag_are_enforced(self):
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("outside", self.config)
        self.assertEqual(failure.exception.status, "profile_not_selected")
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("../p1", self.config)
        self.assertEqual(failure.exception.status, "invalid_profile_id")
        disabled = dict(self.config, adspower_managed_cli_sessions=False)
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("p1", disabled)
        self.assertEqual(failure.exception.status, "managed_sessions_disabled")
        self.cli.assert_not_called()

    def test_registration_mode_can_recover_owned_profile_without_manual_start(self):
        sessions.start_managed_profile("p1", self.config)
        registration_config = dict(
            self.config,
            adspower_managed_cli_sessions=False,
            adspower_managed_cli_registration=True,
        )
        self.assertEqual(
            sessions.list_managed_sessions(registration_config)["profiles"], ["p1"]
        )
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("p2", registration_config)
        self.assertEqual(failure.exception.status, "managed_sessions_disabled")
        sessions.stop_managed_profile("p1", registration_config)
        self.assertEqual(self.active, set())

    def test_prevent_cli_stop_until_managed_profile_closes(self):
        sessions.start_managed_profile("p1", self.config)
        with patch.object(runtime, "status", return_value={"status": "running"}):
            with self.assertRaises(sessions.SessionError) as failure:
                runtime.stop_confirmed()
        self.assertEqual(failure.exception.status, "managed_profiles_still_open")
        self.assertEqual(self.active, {"p1"})
        sessions.stop_managed_profile("p1", self.config)
        sessions.assert_no_managed_profiles()

    def test_close_must_be_confirmed_and_lease_survives_failure(self):
        sessions.start_managed_profile("p1", self.config)
        def fail_close(command, timeout=15, args=()):
            if command == "close-browser":
                raise runtime.ProcessError("cli_execution_failed")
            return self.cli.side_effect(command, timeout=timeout, args=args)
        with patch.object(runtime, "_cli", side_effect=fail_close):
            with self.assertRaises(runtime.ProcessError):
                sessions.stop_managed_profile("p1", self.config)
        state = json.loads((self.home / "managed-profiles.json").read_text())
        self.assertEqual(state["profiles"], ["p1"])
        self.assertEqual(self.active, {"p1"})
        sessions.stop_managed_profile("p1", self.config)

    def test_invalid_cdp_is_closed_and_not_marked_owned(self):
        with patch.object(runtime, "_cli_browser_ws",
                          side_effect=runtime.ProcessError("invalid_debug_address")):
            with self.assertRaises(runtime.ProcessError) as failure:
                sessions.start_managed_profile("p1", self.config)
        self.assertEqual(failure.exception.status, "invalid_debug_address")
        self.assertEqual(self.active, set())
        self.assertEqual(sessions.list_managed_sessions(self.config)["count"], 0)

    def test_reconcile_external_close_and_changed_runtime(self):
        sessions.start_managed_profile("p1", self.config)
        self.active.remove("p1")
        self.assertEqual(sessions.list_managed_sessions(self.config)["count"], 0)
        sessions.start_managed_profile("p1", self.config)
        self.pid = 5678
        with self.assertRaises(sessions.SessionError) as failure:
            sessions.start_managed_profile("p2", self.config)
        self.assertEqual(failure.exception.status, "managed_session_owner_changed")
        self.active.remove("p1")
        self.assertEqual(sessions.list_managed_sessions(self.config)["count"], 0)

    def test_runtime_ownership_is_revalidated_after_cross_process_lock(self):
        from contextlib import contextmanager
        calls = []
        @contextmanager
        def simulated_lock():
            calls.append("file_lock_acquired")
            yield
        with patch.object(sessions, "_file_guard", simulated_lock), patch.object(
            runtime, "_verified_managed_cli", side_effect=lambda: calls.append("verified")
        ):
            sessions.list_managed_sessions(self.config)
        self.assertEqual(calls, ["file_lock_acquired", "verified"])

    def test_timeout_with_failed_cleanup_retains_durable_lease(self):
        def fails_after_open(command, timeout=15, args=()):
            if command == "open-browser":
                self.active.add("p1")
                raise runtime.ProcessError("cli_timeout")
            if command == "close-browser":
                raise runtime.ProcessError("cli_execution_failed")
            return self.cli.side_effect(command, timeout=timeout, args=args)
        with patch.object(runtime, "_cli", side_effect=fails_after_open):
            with self.assertRaises(sessions.SessionError) as failure:
                sessions.start_managed_profile("p1", self.config)
        self.assertEqual(failure.exception.status, "browser_cleanup_failed")
        self.assertEqual(self.active, {"p1"})
        state = json.loads((self.home / "managed-profiles.json").read_text())
        self.assertEqual(state["profiles"], ["p1"])
        # A subsequent explicit close can recover the still-owned browser.
        sessions.stop_managed_profile("p1", self.config)
        self.assertEqual(self.active, set())

    def test_failure_before_launch_does_not_record_owned_profile(self):
        with patch.object(sessions, "_write",
                          side_effect=sessions.SessionError("managed_session_state_unverified")):
            with self.assertRaises(sessions.SessionError):
                sessions.start_managed_profile("p1", self.config)
        self.assertEqual(self.active, set())
        self.assertNotIn("open-browser", [name for name, _ in self.commands])

    def test_private_session_state_rejects_invalid_directory_owner(self):
        with patch("os.getuid", return_value=os.getuid() + 100):
            with self.assertRaises(sessions.SessionError) as failure:
                sessions.list_managed_sessions(self.config)
        self.assertEqual(failure.exception.status, "managed_session_state_unverified")

    def test_config_validates_concurrent_limit_and_boolean(self):
        result = validate_config_structure({"adspower_profile_limit": 12,
                                            "adspower_active_limit": 3,
                                            "adspower_managed_cli_sessions": True})
        self.assertEqual(result["adspower_active_limit"], 3)
        self.assertTrue(result["adspower_managed_cli_sessions"])
        with self.assertRaises(ConfigError):
            validate_config_structure({"adspower_profile_limit": 2,
                                       "adspower_active_limit": 3})
        with self.assertRaises(ConfigError):
            validate_config_structure({"adspower_managed_cli_sessions": "true"})


if __name__ == "__main__":
    unittest.main()
