import unittest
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


if __name__ == "__main__":
    unittest.main()
