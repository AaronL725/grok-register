import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app_config import DEFAULT_CONFIG
from web import server


class AdsPowerWebTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)

    def tearDown(self):
        self.client.close()

    def test_disabled_route_never_inspects_cli(self):
        with patch.object(server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG)), patch(
            "adspower_diagnostics.inspect_local_prerequisites"
        ) as inspect:
            response = self.client.get("/api/adspower/diagnostics")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {
            "status": "disabled", "cli_present": None, "credentials_present": None,
        })
        inspect.assert_not_called()

    def test_enabled_route_returns_only_local_prerequisites(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True)
        with patch.object(server, "_load_config_if_idle", return_value=cfg), patch(
            "adspower_diagnostics.shutil.which", return_value="/private/bin/adspower-browser"
        ), patch.dict("os.environ", {"ADS_API_KEY": "test-secret"}):
            response = self.client.get("/api/adspower/diagnostics")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["status"], "unverified")
        self.assertTrue(response.json()["credentials_present"])
        self.assertNotIn("test-secret", response.text)
        self.assertNotIn("/private/bin", response.text)

    def test_foreign_origin_does_not_trigger_diagnostics(self):
        with patch.object(server, "_load_config_if_idle") as load:
            response = self.client.get("/api/adspower/diagnostics", headers={
                "Origin": "https://attacker.example",
            })
        self.assertEqual(response.status_code, 403)
        load.assert_not_called()

    def test_installer_rejects_nonlocal_client(self):
        response = self.client.get("/api/adspower/install-preview")
        self.assertEqual(response.status_code, 403)

    def test_installer_requires_enabled_feature(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG)
        ), patch("adspower_installer.preview_latest") as preview:
            response = self.client.get("/api/adspower/install-preview")
        self.assertEqual(response.status_code, 409)
        preview.assert_not_called()

    def test_installer_requires_confirmation(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_installer.install_confirmed") as install:
            response = self.client.post("/api/adspower/install", json={
                "version": "2.1.7", "confirm": False,
            })
        self.assertEqual(response.status_code, 400)
        install.assert_not_called()

    def test_confirmed_install_delegates_to_independent_installer(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_installer.install_confirmed", return_value={
            "installed": True, "version": "2.1.7",
        }) as install:
            response = self.client.post("/api/adspower/install", json={
                "version": "2.1.7", "confirm": True,
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["version"], "2.1.7")
        install.assert_called_once_with("2.1.7")

    def test_profile_catalog_rejects_disabled_feature(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG)
        ), patch("adspower_runtime.AdsPowerLocalApi.profiles") as list_profiles:
            response = self.client.get("/api/adspower/profiles")
        self.assertEqual(response.status_code, 409)
        list_profiles.assert_not_called()

    def test_explicit_local_cli_readonly_mode_does_not_call_raw_api(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_readonly=True)
        result = {"profiles": [{"profile_id": "p1", "name": "Local", "group_name": ""}],
                  "count": 1, "page": 1, "total": 1,
                  "access_model": "managed_cli_local_process",
                  "authenticated": None}
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.profiles_via_managed_cli",
                 return_value=result) as cli, patch(
            "adspower_runtime.AdsPowerLocalApi.profiles"
        ) as raw:
            response = self.client.get("/api/adspower/profiles")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["access_model"], "managed_cli_local_process")
        self.assertIsNone(response.json()["authenticated"])
        cli.assert_called_once_with(1)
        raw.assert_not_called()

    def test_local_cli_readonly_mode_rejects_unverified_process(self):
        from adspower_runtime_process import ProcessError
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_readonly=True)
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.profiles_via_managed_cli",
                 side_effect=ProcessError("runtime_ownership_unverified")):
            response = self.client.get("/api/adspower/profiles")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "runtime_ownership_unverified")

    def test_profile_catalog_exposes_only_sanitized_metadata(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_runtime.AdsPowerLocalApi.profiles", return_value={
            "profiles": [{"profile_id": "test_1", "name": "Owned site", "group_name": ""}],
            "count": 1, "page": 1, "total": 1
        }):
            response = self.client.get("/api/adspower/profiles")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["profiles"][0]["profile_id"], "test_1")
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_confirmed_smoke_uses_owned_managed_cli_when_explicitly_enabled(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_owned_page=True,
                   adspower_profile_ids="test_1")
        result = {"ok": True, "profile_id": "test_1",
                  "page": "self_authored_data_url",
                  "access_model": "managed_cli_local_process",
                  "authenticated": None}
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.smoke_owned_page_via_managed_cli",
                 return_value=result) as cli, patch(
            "adspower_runtime.smoke_owned_page"
        ) as http:
            response = self.client.post("/api/adspower/smoke", json={
                "confirm": True, "profile_id": "test_1"
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["page"], "self_authored_data_url")
        self.assertIsNone(response.json()["authenticated"])
        cli.assert_called_once_with("test_1", cfg)
        http.assert_not_called()

    def test_managed_cli_smoke_fails_closed_on_bad_process_ownership(self):
        from adspower_runtime_process import ProcessError
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_owned_page=True)
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.smoke_owned_page_via_managed_cli",
                 side_effect=ProcessError("runtime_ownership_unverified")):
            response = self.client.post("/api/adspower/smoke", json={
                "confirm": True, "profile_id": "test_1"
            })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "runtime_ownership_unverified")

    def test_smoke_requires_explicit_selection(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_runtime.smoke_owned_page") as smoke:
            response = self.client.post("/api/adspower/smoke", json={
                "confirm": False, "profile_id": "test_1"
            })
        self.assertEqual(response.status_code, 400)
        smoke.assert_not_called()

    def test_unreachable_runtime_authentication_is_unknown(self):
        from adspower_runtime import RuntimeErrorLocal
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_runtime.AdsPowerLocalApi.status",
                 side_effect=RuntimeErrorLocal("service_unavailable")):
            response = self.client.get("/api/adspower/runtime-status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "service_unavailable",
            "authenticated": None,
            "profile_permission": "not_checked",
        })

    def test_frontend_favicon_routes(self):
        with tempfile.TemporaryDirectory() as directory:
            icon = Path(directory) / "favicon.svg"
            icon.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
            with patch.object(server, "FRONTEND_DIST", Path(directory)):
                for path in ("/favicon.svg", "/favicon.ico"):
                    with self.subTest(path=path):
                        response = self.client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.headers["content-type"], "image/svg+xml")
                        self.assertIn("<svg", response.text)
                icon.unlink()
                self.assertEqual(self.client.get("/favicon.svg").status_code, 404)

    def test_cli_lifecycle_needs_explicit_confirmation(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_runtime_process.start_confirmed") as start:
            response = self.client.post("/api/adspower/cli-lifecycle", json={
                "confirm": False, "action": "start",
            })
        self.assertEqual(response.status_code, 400)
        start.assert_not_called()

    def test_cli_start_returns_only_sanitized_status(self):
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG, adspower_enabled=True)
        ), patch("adspower_runtime_process.start_confirmed", return_value={
            "status": "running", "port": 50325
        }):
            response = self.client.post("/api/adspower/cli-lifecycle", json={
                "confirm": True, "action": "start",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "running")

    def test_failed_config_save_restores_previous_settings(self):
        previous = dict(DEFAULT_CONFIG)
        with patch.dict(server.engine.config, previous, clear=True), patch.dict(
            server._job_state, {"running": False}
        ), patch.object(server, "_maintenance_state", None), patch.object(
            server.engine, "load_config"
        ), patch.object(
            server.engine, "save_config", side_effect=server.engine.ConfigError("disk full")
        ):
            response = self.client.put("/api/config", json={"adspower_enabled": True})
            self.assertEqual(server.engine.config, previous)
        self.assertEqual(response.status_code, 500)

    def test_kernel_install_requires_saved_version_and_explicit_opt_in(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_kernel_version="157")
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.install_chrome_kernel_confirmed") as install:
            response = self.client.post("/api/adspower/kernel",
                                        json={"confirm": True, "version": "157"})
        self.assertEqual(response.status_code, 409)
        install.assert_not_called()

        cfg["adspower_managed_cli_owned_page"] = True
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.install_chrome_kernel_confirmed") as install:
            wrong = self.client.post("/api/adspower/kernel",
                                     json={"confirm": True, "version": "158"})
            unconfirmed = self.client.post("/api/adspower/kernel",
                                           json={"confirm": False, "version": "157"})
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(unconfirmed.status_code, 400)
        install.assert_not_called()

    def test_kernel_install_returns_only_sanitized_success(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_owned_page=True,
                   adspower_kernel_version="157")
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("adspower_runtime_process.install_chrome_kernel_confirmed",
                 return_value={"installed": True, "kernel_type": "Chrome",
                               "kernel_version": "157"}) as install:
            response = self.client.post("/api/adspower/kernel",
                                        json={"confirm": True, "version": "157"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["installed"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        install.assert_called_once_with("157")



    def test_managed_session_endpoints_are_explicit_and_local_only(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_sessions=True,
                   adspower_profile_ids="p1", adspower_active_limit=1)
        result = {"profiles": ["p1"], "selected": ["p1"], "capacity": 1,
                  "count": 1, "authenticated": None}
        with patch.object(server, "_load_config_if_idle", return_value=cfg), patch.object(
            server, "_require_local_installer"
        ), patch("adspower_sessions.list_managed_sessions", return_value=result) as listing:
            response = self.client.get("/api/adspower/sessions")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["profiles"], ["p1"])
        self.assertIsNone(response.json()["authenticated"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        listing.assert_called_once_with(cfg)

        opened = {"profile_id": "p1", "status": "running"}
        closed = {"profile_id": "p1", "status": "stopped"}
        with patch.object(server, "_load_config_if_idle", return_value=cfg), patch.object(
            server, "_require_local_installer"
        ), patch("adspower_sessions.start_managed_profile", return_value=opened) as start, patch(
            "adspower_sessions.stop_managed_profile", return_value=closed
        ) as stop:
            response = self.client.post("/api/adspower/sessions", json={
                "confirm": True, "action": "start", "profile_id": "p1"
            })
            response2 = self.client.post("/api/adspower/sessions", json={
                "confirm": True, "action": "stop", "profile_id": "p1"
            })
        self.assertEqual(response.json()["status"], "running")
        self.assertEqual(response2.json()["status"], "stopped")
        start.assert_called_once_with("p1", cfg)
        stop.assert_called_once_with("p1", cfg)

    def test_managed_session_action_requires_confirmation(self):
        with patch.object(server, "_require_local_installer"), patch(
            "adspower_sessions.start_managed_profile"
        ) as start:
            for body in ({"action": "start", "profile_id": "p1"},
                         {"confirm": False, "action": "start", "profile_id": "p1"},
                         {"confirm": True, "action": "delete", "profile_id": "p1"},
                         {"confirm": True, "action": "start", "profile_id": 1}):
                with self.subTest(body=body):
                    self.assertEqual(self.client.post("/api/adspower/sessions",
                                      json=body).status_code, 400)
        start.assert_not_called()

    def test_managed_session_rejects_external_clients(self):
        response = self.client.post("/api/adspower/sessions", json={
            "confirm": True, "action": "start", "profile_id": "p1"
        })
        self.assertEqual(response.status_code, 403)

    def test_managed_session_vendor_failure_is_sanitized(self):
        from adspower_sessions import SessionError
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_sessions=True)
        with patch.object(server, "_load_config_if_idle", return_value=cfg), patch.object(
            server, "_require_local_installer"
        ), patch("adspower_sessions.start_managed_profile",
                 side_effect=SessionError("managed_profile_capacity_reached")):
            response = self.client.post("/api/adspower/sessions", json={
                "confirm": True, "action": "start", "profile_id": "p1"
            })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "managed_profile_capacity_reached")


    def test_owned_signup_sandbox_requires_saved_profile_and_confirmation(self):
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_owned_page=True, adspower_profile_ids="owned1")
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("owned_signup_e2e.run_owned_signup", return_value={
            "ok": True, "backend": "adspower",
            "target": "loopback_signup_sandbox", "simulated": True,
        }) as execute:
            missing = self.client.post("/api/adspower/sandbox-signup", json={
                "profile_id": "owned1", "confirm": False,
            })
            unselected = self.client.post("/api/adspower/sandbox-signup", json={
                "profile_id": "unselected", "confirm": True,
            })
            success = self.client.post("/api/adspower/sandbox-signup", json={
                "profile_id": "owned1", "confirm": True,
            })
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(unselected.status_code, 409)
        self.assertEqual(success.status_code, 200)
        self.assertTrue(success.json()["simulated"])
        self.assertEqual(success.headers["cache-control"], "no-store")
        execute.assert_called_once_with("adspower", profile_id="owned1", config=cfg)

    def test_owned_signup_browser_error_is_reported_as_test_failure(self):
        from owned_signup_e2e import SandboxFlowError
        cfg = dict(DEFAULT_CONFIG, adspower_enabled=True,
                   adspower_managed_cli_owned_page=True, adspower_profile_ids="owned1")
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=cfg
        ), patch("owned_signup_e2e.run_owned_signup",
                 side_effect=SandboxFlowError("sandbox_browser_failed")):
            response = self.client.post("/api/adspower/sandbox-signup", json={
                "profile_id": "owned1", "confirm": True,
            })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "sandbox_browser_failed")

    def test_owned_signup_sandbox_blocks_remote_and_disabled_requests(self):
        self.assertEqual(self.client.post("/api/adspower/sandbox-signup", json={
            "profile_id": "owned1", "confirm": True,
        }).status_code, 403)
        with patch.object(server, "_require_local_installer"), patch.object(
            server, "_load_config_if_idle", return_value=dict(DEFAULT_CONFIG)
        ), patch("owned_signup_e2e.run_owned_signup") as execute:
            response = self.client.post("/api/adspower/sandbox-signup", json={
                "profile_id": "owned1", "confirm": True,
            })
        self.assertEqual(response.status_code, 409)
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
