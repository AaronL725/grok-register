import os
from contextlib import contextmanager, nullcontext
import json
import sys
from types import SimpleNamespace
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import adspower_runtime_process as runtime


class ProcessTests(unittest.TestCase):
    @staticmethod
    def _owned_browser_test_home():
        from contextlib import ExitStack
        stack = ExitStack()
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(runtime, "runtime_home", return_value=Path(directory)))
        stack.enter_context(patch.object(runtime, "_owned_vendor_pid", return_value=44321))
        return stack

    def test_private_home_and_no_key_in_command_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "cli"
            binary.write_text("stub")
            output = Mock(returncode=0, stdout="[i] Adspower program is not running", stderr="")
            with patch.object(runtime, "managed_binary", return_value=binary), patch.object(
                runtime, "runtime_home", return_value=Path(directory) / "private"
            ), patch("subprocess.run", return_value=output) as run, patch.dict(
                "os.environ", {"ADS_API_KEY": "my-secret"}, clear=False
            ):
                self.assertEqual(runtime.status(), {"status": "stopped"})
            arguments = run.call_args.args[0]
            self.assertEqual(arguments, [str(binary), "status"])
            self.assertNotIn("my-secret", arguments)
            self.assertEqual(run.call_args.kwargs["env"]["HOME"], str(Path(directory) / "private"))
            self.assertEqual((Path(directory) / "private").stat().st_mode & 0o777, 0o700)

    def test_cli_inherits_trusted_ca_and_not_arbitrary_node_options(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "cli"
            binary.write_text("stub")
            output = Mock(returncode=0, stdout="[i] Adspower program is not running", stderr="")
            with patch.object(runtime, "managed_binary", return_value=binary), patch.object(
                runtime, "runtime_home", return_value=Path(directory) / "private"
            ), patch("subprocess.run", return_value=output) as run, patch.dict(
                "os.environ", {
                    "ADS_API_KEY": "local-key",
                    "NODE_EXTRA_CA_CERTS": "/tmp/ca.pem",
                    "NODE_USE_ENV_PROXY": "1",
                    "HTTPS_PROXY": "http://proxy.local:3128",
                    "NODE_OPTIONS": "--require /tmp/untrusted.js",
                }, clear=True
            ):
                runtime.status()
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["NODE_EXTRA_CA_CERTS"], "/tmp/ca.pem")
            self.assertEqual(env["NODE_USE_ENV_PROXY"], "1")
            self.assertEqual(env["HTTPS_PROXY"], "http://proxy.local:3128")
            self.assertNotIn("NODE_OPTIONS", env)

    def test_explicit_cli_port_is_validated_and_inherited(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "ads"
            binary.write_text("stub")
            output = Mock(returncode=0, stdout="[i] Adspower program is not running", stderr="")
            with patch.object(runtime, "managed_binary", return_value=binary), patch.object(
                runtime, "runtime_home", return_value=Path(directory) / "private"
            ), patch("subprocess.run", return_value=output) as run, patch.dict(
                "os.environ", {"API_PORT": "50327"}, clear=True
            ):
                runtime.status()
                self.assertEqual(run.call_args.kwargs["env"]["API_PORT"], "50327")
            for port in ("0", "80", "65536", "abc", "50325;echo unsafe"):
                with self.subTest(port=port), patch.object(
                    runtime, "managed_binary", return_value=binary
                ), patch.object(runtime, "runtime_home",
                                return_value=Path(directory) / "private"), patch.dict(
                    "os.environ", {"API_PORT": port}, clear=True
                ), patch("subprocess.run") as run:
                    with self.assertRaises(runtime.ProcessError) as error:
                        runtime.status()
                    self.assertEqual(error.exception.status, "invalid_port")
                    run.assert_not_called()

    def test_cli_auth_failure_is_ambiguous_and_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "cli"
            binary.write_text("stub")
            output = Mock(returncode=1, stdout="ERROR - ERR\\nERROR - INVALID", stderr="private-key")
            with patch.object(runtime, "managed_binary", return_value=binary), patch.object(
                runtime, "runtime_home", return_value=Path(directory) / "private"
            ), patch("subprocess.run", return_value=output):
                with self.assertRaises(runtime.ProcessError) as failure:
                    runtime._cli("start", timeout=2)
            self.assertEqual(failure.exception.status, "cli_auth_or_login_rejected")
            self.assertNotIn("private-key", str(failure.exception))

    def test_official_cli_can_report_fatal_auth_error_with_exit_zero(self):
        # Upstream START_API_SERVER_FAIL currently calls process.exit(0).
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "cli"
            binary.write_text("stub")
            output = Mock(
                returncode=0,
                stdout="ERROR - ERR\nERROR - INVALID",
                stderr="private-api-key-must-not-escape",
            )
            with patch.object(runtime, "managed_binary", return_value=binary), patch.object(
                runtime, "runtime_home", return_value=Path(directory) / "private"
            ), patch("subprocess.run", return_value=output):
                with self.assertRaises(runtime.ProcessError) as failure:
                    runtime._cli("start", timeout=2)
            self.assertEqual(failure.exception.status, "cli_auth_or_login_rejected")
            self.assertNotIn("private-api-key", str(failure.exception))

    def test_known_status_variants(self):
        with patch.object(runtime, "_cli", return_value="[i] Adspower program is running at:\n - http://local.adspower.net:50325"):
            self.assertEqual(runtime.status(), {"status": "running", "port": 50325})
        with patch.object(runtime, "_cli", return_value="unexpected output"):
            self.assertEqual(runtime.status(), {"status": "unverified"})

    def test_start_requires_key_and_stopped_state(self):
        with patch.dict("os.environ", {"ADS_API_KEY": ""}):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.start_confirmed()
        self.assertEqual(exc.exception.status, "missing_credentials")
        with patch.dict("os.environ", {"ADS_API_KEY": "secret"}), patch.object(
            runtime, "status", return_value={"status": "running", "port": 50325}
        ), patch.object(runtime, "_cli") as cli:
            with self.assertRaises(runtime.ProcessError):
                runtime.start_confirmed()
        cli.assert_not_called()

    def test_explicit_start_checks_status_after_execution(self):
        with patch.dict("os.environ", {"ADS_API_KEY": "test"}), patch.object(
            runtime, "status", side_effect=[{"status": "stopped"}, {"status": "running", "port": 50400}]
        ), patch.object(runtime, "_cli", return_value="") as cli:
            result = runtime.start_confirmed()
        self.assertEqual(result["port"], 50400)
        cli.assert_called_once_with("start", timeout=90)

    def test_concurrent_start_and_stop_are_serialized(self):
        first_started = threading.Event()
        release_first = threading.Event()
        statuses = iter([
            {"status": "stopped"},
            {"status": "running", "port": 50325},
            {"status": "running", "port": 50325},
            {"status": "stopped"},
        ])
        calls = []
        def cli(command, timeout=15):
            calls.append(command)
            if command == "start":
                first_started.set()
                self.assertTrue(release_first.wait(timeout=4))
            return ""
        errors = []
        def run(fn):
            try:
                fn()
            except Exception as exc:
                errors.append(exc)
        with patch.dict("os.environ", {"ADS_API_KEY": "test"}), patch.object(
            runtime, "status", side_effect=lambda: next(statuses)
        ), patch.object(runtime, "_cli", side_effect=cli):
            start = threading.Thread(target=run, args=(runtime.start_confirmed,))
            stop = threading.Thread(target=run, args=(runtime.stop_confirmed,))
            start.start()
            self.assertTrue(first_started.wait(timeout=4))
            stop.start()
            self.assertFalse(any(cmd == "stop" for cmd in calls))
            release_first.set()
            start.join(timeout=4)
            stop.join(timeout=4)
        self.assertFalse(errors)
        self.assertEqual(calls, ["start", "stop"])

    def test_start_auth_failure_cleans_verified_detached_child(self):
        calls = []
        def fake_cli(command, timeout=15):
            calls.append(command)
            if command == "start":
                raise runtime.ProcessError("cli_auth_or_login_rejected")
            return ""
        with patch.dict("os.environ", {"ADS_API_KEY": "test"}), patch.object(
            runtime, "status", return_value={"status": "stopped"}
        ), patch.object(runtime, "_cli", side_effect=fake_cli), patch.object(
            runtime, "_owned_vendor_pid", side_effect=[123, None]
        ):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.start_confirmed()
        self.assertEqual(exc.exception.status, "cli_auth_or_login_rejected")
        self.assertEqual(calls, ["start", "stop"])

    def test_stop_cleans_owned_child_even_if_api_never_started(self):
        with patch.object(runtime, "status", return_value={"status": "stopped"}), patch.object(
            runtime, "_owned_vendor_pid", side_effect=[123, None, None]
        ), patch.object(runtime, "_cli", return_value="") as cli:
            result = runtime.stop_confirmed()
        self.assertEqual(result, {"status": "stopped"})
        cli.assert_called_once_with("stop", timeout=30)

    def test_never_signal_unverified_pid_from_vendor_state(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            state_dir = home / ".adspowerCli"
            state_dir.mkdir()
            (state_dir / runtime._VENDOR_STATE_NAME).write_text(
                '{"pid": "123", "apiKey": "sensitive-do-not-log"}', encoding="utf-8"
            )
            with patch.object(runtime, "runtime_home", return_value=home), patch.object(
                runtime, "install_root", return_value=home / "managed"
            ), patch.object(
                runtime.Path, "read_bytes", return_value=b"node\0/usr/local/bin/unrelated-program\0"
            ):
                self.assertIsNone(runtime._owned_vendor_pid())

    def test_owned_pid_requires_matching_vendor_state_and_managed_js(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "runtime"
            state_dir = home / ".adspowerCli"
            state_dir.mkdir(parents=True)
            (state_dir / runtime._VENDOR_STATE_NAME).write_text(
                '{"pid":"12345","status":"doing","apiKey":"private"}',
                encoding="utf-8",
            )
            managed = root / "adspower-cli"
            script = managed / "versions" / "2.1.7" / "lib" / "node_modules" / "adspower-browser" / "cwd" / "lib" / "main.min.js"
            command = b"node\0" + str(script).encode() + b"\0"
            with patch.object(runtime, "runtime_home", return_value=home), patch.object(
                runtime, "install_root", return_value=managed
            ), patch.object(runtime.Path, "read_bytes", return_value=command):
                self.assertEqual(runtime._owned_vendor_pid(), 12345)

    def test_cleanup_failure_is_reported_not_silenced(self):
        with patch.dict("os.environ", {"ADS_API_KEY": "test"}), patch.object(
            runtime, "status", return_value={"status": "stopped"}
        ), patch.object(runtime, "_cli", side_effect=[
            runtime.ProcessError("cli_auth_or_login_rejected"),
            runtime.ProcessError("cli_execution_failed"),
        ]), patch.object(runtime, "_owned_vendor_pid", return_value=123):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.start_confirmed()
        self.assertEqual(exc.exception.status, "runtime_cleanup_failed")

    def test_vendor_pid_file_disappearing_does_not_hide_live_child(self):
        with patch.object(runtime, "_owned_vendor_pid", return_value=123), patch.object(
            runtime, "_is_managed_vendor_child", return_value=True
        ), patch.object(runtime, "time") as clock, patch.object(
            runtime, "_cli", return_value=""
        ) as cli:
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime._clean_owned_vendor_child()
        self.assertEqual(exc.exception.status, "runtime_cleanup_unverified")
        cli.assert_called_once_with("stop", timeout=30)
        self.assertEqual(clock.sleep.call_count, 10)

    def test_cleanup_waits_for_delayed_child_exit(self):
        with patch.object(runtime, "_owned_vendor_pid", return_value=123), patch.object(
            runtime, "_is_managed_vendor_child", side_effect=[True, True, False]
        ), patch.object(runtime, "time") as clock, patch.object(
            runtime, "_cli", return_value=""
        ) as cli:
            self.assertTrue(runtime._clean_owned_vendor_child())
        cli.assert_called_once_with("stop", timeout=30)
        self.assertEqual(clock.sleep.call_count, 2)

    def test_node_script_argument_on_non_node_process_is_not_owned(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            managed = root / "adspower-cli"
            script = managed / "versions" / "2.1.7" / "cwd" / "lib" / "main.min.js"
            with patch.object(runtime, "install_root", return_value=managed), patch.object(
                runtime.Path, "read_bytes", return_value=b"python3\0" + str(script).encode() + b"\0"
            ):
                self.assertFalse(runtime._is_managed_vendor_child(12345))

    def test_stop_does_not_run_when_already_stopped(self):
        with patch.object(runtime, "status", return_value={"status": "stopped"}), patch.object(
            runtime, "_cli"
        ) as cli:
            with self.assertRaises(runtime.ProcessError):
                runtime.stop_confirmed()
        cli.assert_not_called()


    def test_managed_cli_readonly_sanitizes_vendor_catalog(self):
        raw = ('Executing command: get-browser-list, params: {"page":1,"limit":50}\\n'
               'Result:\\n{"list":[{"profile_id":"p1","name":"Owned",'
               '"group_name":"A","password":"DO-NOT-EXPOSE","cookie":"private"},'
               '{"profile_id":"../bad","name":"ignored"}],"total":2}\\n')
        with patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", return_value=raw
        ) as cli:
            result = runtime.profiles_via_managed_cli()
        self.assertEqual(result["profiles"], [{
            "profile_id": "p1", "name": "Owned", "group_name": "A"
        }])
        self.assertEqual(result["access_model"], "managed_cli_local_process")
        self.assertIsNone(result["authenticated"])
        self.assertNotIn("DO-NOT-EXPOSE", json.dumps(result))
        cli.assert_called_once_with("get-browser-list", timeout=30,
                                    args=('{"page":1,"limit":50}',))

    def test_managed_cli_readonly_requires_verified_owner(self):
        with patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(runtime, "_verified_managed_cli",
                          side_effect=runtime.ProcessError("runtime_ownership_unverified")), patch.object(
            runtime, "_cli"
        ) as cli:
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.profiles_via_managed_cli()
        self.assertEqual(exc.exception.status, "runtime_ownership_unverified")
        cli.assert_not_called()

    def test_managed_cli_readonly_refuses_unclear_response(self):
        for output in ("garbage", 'Executing command: get-browser-list, params: {"page":1}', '{"message":"error"}'):
            with self.subTest(output=output), patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(
                runtime, "_verified_managed_cli", return_value=50325
            ), patch.object(runtime, "_cli", return_value=output):
                with self.assertRaises(runtime.ProcessError) as exc:
                    runtime.profiles_via_managed_cli()
                self.assertEqual(exc.exception.status, "invalid_response")

    def test_readonly_catalog_and_kernel_require_crossworker_guard(self):
        calls = []
        guard_active = [False]

        @contextmanager
        def guard():
            calls.append("lock_acquired")
            guard_active[0] = True
            try:
                yield
            finally:
                guard_active[0] = False
                calls.append("lock_released")

        def verified():
            self.assertTrue(guard_active[0])
            calls.append("verified")
            return 50325

        def fake_cli(command, timeout=15, args=()):
            self.assertTrue(guard_active[0])
            calls.append(command)
            if command == "get-browser-list":
                return '{"list":[],"total":0}'
            if command == "download-kernel":
                return '{"status":"completed"}'
            raise AssertionError(command)

        with patch("adspower_sessions.coordinate_cli_lifecycle", side_effect=guard), patch.object(
            runtime, "_verified_managed_cli", side_effect=verified
        ), patch.object(runtime, "_cli", side_effect=fake_cli):
            runtime.profiles_via_managed_cli()
            runtime.install_chrome_kernel_confirmed("157")
        self.assertEqual(calls, [
            "lock_acquired", "verified", "get-browser-list", "lock_released",
            "lock_acquired", "verified", "download-kernel", "lock_released",
        ])

    def test_managed_cli_owner_and_key_are_bound_to_private_home(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "runtime"
            home.mkdir(mode=0o700)
            store = home / ".adspowerCli"
            store.mkdir(mode=0o700)
            (store / runtime._VENDOR_STATE_NAME).write_text(
                json.dumps({"apiKey": "test-private-key"}), encoding="utf-8"
            )
            with patch.object(runtime, "runtime_home", return_value=home), patch.object(
                runtime, "status", return_value={"status": "running", "port": 50325}
            ), patch.object(runtime, "_owned_vendor_pid", return_value=os.getpid()), patch.dict(
                "os.environ", {"ADS_API_KEY": "test-private-key"}
            ):
                self.assertEqual(runtime._verified_managed_cli(), 50325)
                os.environ["ADS_API_KEY"] = "different-key"
                with self.assertRaises(runtime.ProcessError) as exc:
                    runtime._verified_managed_cli()
                self.assertEqual(exc.exception.status, "runtime_credential_mismatch")
            home.chmod(0o755)
            with patch.object(runtime, "runtime_home", return_value=home):
                with self.assertRaises(runtime.ProcessError) as exc:
                    runtime._verified_managed_cli()
            self.assertEqual(exc.exception.status, "runtime_ownership_unverified")


    def test_managed_cli_opens_selected_owned_page_and_closes_profile(self):
        commands = []
        def fake_cli(command, timeout=15, args=()):
            commands.append((command, args))
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return ('Result:\\n{"ws":{"puppeteer":'
                        '"ws://127.0.0.1:63000/devtools/browser/0123abcd-4567"}}')
            if command == "close-browser":
                return "Done"
            raise AssertionError(command)
        tab = Mock()
        tab.html = "<html><h1>Authorized Test</h1></html>"
        browser = Mock()
        browser.new_tab.return_value = tab
        chromium = Mock(return_value=browser)
        config = {"adspower_enabled": True,
                  "adspower_managed_cli_owned_page": True,
                  "adspower_profile_ids": "example1"}
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", side_effect=fake_cli
        ), patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(Chromium=chromium)}):
            result = runtime.smoke_owned_page_via_managed_cli("example1", config)
        self.assertTrue(result["ok"])
        self.assertEqual(result["page"], "self_authored_data_url")
        self.assertEqual(result["access_model"], "managed_cli_local_process")
        self.assertIsNone(result["authenticated"])
        self.assertEqual([c[0] for c in commands],
                         ["get-browser-active", "open-browser", "close-browser",
                          "get-browser-active"])
        self.assertEqual(json.loads(commands[1][1][0])["headless"], "1")
        self.assertEqual(commands[1][1][0].find("example1") >= 0, True)
        tab.close.assert_called_once()
        chromium.assert_called_once_with(
            "ws://127.0.0.1:63000/devtools/browser/0123abcd-4567"
        )

    def test_managed_cli_owned_page_requires_explicit_opt_in_and_selection(self):
        config = {"adspower_enabled": True, "adspower_profile_ids": "example1"}
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli") as verified:
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.smoke_owned_page_via_managed_cli("example1", config)
        self.assertEqual(exc.exception.status, "browser_test_disabled")
        verified.assert_not_called()
        config["adspower_managed_cli_owned_page"] = True
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli") as verified:
            with self.assertRaises(Exception) as exc:
                runtime.smoke_owned_page_via_managed_cli("not_selected", config)
        self.assertIn("profile_not_selected", str(exc.exception))
        verified.assert_not_called()

    def test_managed_cli_refuses_to_take_over_already_open_profile(self):
        config = {"adspower_enabled": True, "adspower_managed_cli_owned_page": True,
                  "adspower_profile_ids": "example1"}
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", return_value='{"status":"Active"}'
        ) as cli:
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.smoke_owned_page_via_managed_cli("example1", config)
        self.assertEqual(exc.exception.status, "profile_already_open")
        cli.assert_called_once()

    def test_managed_cli_invalid_cdp_address_still_closes_launched_profile(self):
        config = {"adspower_enabled": True, "adspower_managed_cli_owned_page": True,
                  "adspower_profile_ids": "example1"}
        commands = []
        def fake_cli(command, timeout=15, args=()):
            commands.append(command)
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://192.0.2.1:4444/devtools/browser/abc"}}'
            return "closed"
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", side_effect=fake_cli
        ):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.smoke_owned_page_via_managed_cli("example1", config)
        self.assertEqual(exc.exception.status, "invalid_debug_address")
        self.assertEqual(commands, ["get-browser-active", "open-browser",
                                    "close-browser", "get-browser-active"])

    def test_managed_cli_fails_closed_if_cleanup_cannot_be_confirmed(self):
        config = {"adspower_enabled": True, "adspower_managed_cli_owned_page": True,
                  "adspower_profile_ids": "example1"}
        def fake_cli(command, timeout=15, args=()):
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://127.0.0.1:62000/devtools/browser/abc"}}'
            raise runtime.ProcessError("cli_execution_failed")
        tab = Mock()
        tab.html = "Authorized Test"
        browser = Mock()
        browser.new_tab.return_value = tab
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", side_effect=fake_cli
        ), patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(
            Chromium=Mock(return_value=browser)
        )}):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.smoke_owned_page_via_managed_cli("example1", config)
        self.assertEqual(exc.exception.status, "browser_cleanup_failed")

    def test_chrome_kernel_install_requires_complete_and_valid_version(self):
        with patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", return_value='{"status":"completed"}'
        ) as cli:
            result = runtime.install_chrome_kernel_confirmed("157")
        self.assertEqual(result, {"installed": True, "kernel_type": "Chrome",
                                  "kernel_version": "157"})
        self.assertEqual(cli.call_args.args[0], "download-kernel")
        self.assertEqual(json.loads(cli.call_args.kwargs["args"][0]),
                         {"kernel_type": "Chrome", "kernel_version": "157"})
        with patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(runtime, "_verified_managed_cli", return_value=50325), patch.object(
            runtime, "_cli", return_value='{"status":"installing"}'
        ):
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.install_chrome_kernel_confirmed("157")
        self.assertEqual(exc.exception.status, "kernel_installation_unverified")
        with patch("adspower_sessions.coordinate_cli_lifecycle", return_value=nullcontext()), patch.object(runtime, "_verified_managed_cli") as verified:
            with self.assertRaises(runtime.ProcessError) as exc:
                runtime.install_chrome_kernel_confirmed("bad")
        self.assertEqual(exc.exception.status, "invalid_kernel_version")
        verified.assert_not_called()



    def test_scoped_managed_browser_exposes_real_client_and_closes_on_caller_error(self):
        commands = []
        def fake_cli(command, timeout=15, args=()):
            commands.append(command)
            if command == "get-browser-active":
                return '{"status":"Inactive"}'
            if command == "open-browser":
                return '{"ws":{"puppeteer":"ws://127.0.0.1:63000/devtools/browser/abcd"}}'
            if command == "close-browser":
                return "Done"
            raise AssertionError(command)
        browser = Mock()
        config = {"adspower_enabled": True,
                  "adspower_managed_cli_owned_page": True,
                  "adspower_profile_ids": "test1"}
        with self._owned_browser_test_home(), patch.object(runtime, "_verified_managed_cli", return_value=50327), patch.object(
            runtime, "_cli", side_effect=fake_cli
        ), patch.dict(sys.modules, {"DrissionPage": SimpleNamespace(
            Chromium=Mock(return_value=browser)
        )}):
            with self.assertRaisesRegex(ValueError, "caller-error"):
                with runtime.temporary_managed_browser("test1", config) as client:
                    self.assertIs(client, browser)
                    raise ValueError("caller-error")
        self.assertEqual(commands, ["get-browser-active", "open-browser",
                                    "close-browser", "get-browser-active"])



if __name__ == "__main__":
    unittest.main()
