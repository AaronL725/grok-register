import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, "web dependencies not installed")
class OutlookWebApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from web import server
        cls.server = server
        cls.client = TestClient(server.app)

    def setUp(self):
        with self.server._job_lock:
            self.server._job_state["running"] = False
            self.server._maintenance_state = None

    def _load_for_path(self, path):
        cfg = dict(self.server.engine.DEFAULT_CONFIG)
        cfg["outlook_accounts_file"] = str(path)
        def load():
            self.server.engine.config.clear()
            self.server.engine.config.update(cfg)
            return self.server.engine.config
        return load

    def test_pool_api_roundtrip_is_no_store_and_config_has_no_secrets(self):
        row = "u@example.com----pw----client----secret-refresh-token----auto\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outlook.txt"
            loader = self._load_for_path(path)
            with patch.object(self.server.engine, "load_config", side_effect=loader):
                version = self.client.get("/api/mailboxes/outlook").json()["version"]
                put = self.client.put("/api/mailboxes/outlook", json={"data": row, "version": version})
                self.assertEqual(put.status_code, 200)
                self.assertEqual(put.headers.get("cache-control"), "no-store")
                self.assertEqual(put.headers.get("x-content-type-options"), "nosniff")
                get = self.client.get("/api/mailboxes/outlook")
                self.assertEqual(get.status_code, 200)
                self.assertEqual(get.json()["count"], 1)
                self.assertIn("secret-refresh-token", get.json()["data"])
                self.assertNotIn("secret-refresh-token", repr(get.json()["accounts"]))
                config = self.client.get("/api/config").json()["config"]
                self.assertEqual(config["outlook_accounts_file"], str(path))
                self.assertNotIn("secret-refresh-token", repr(config))

    def test_stale_editor_cannot_overwrite_file_or_changed_source(self):
        first = "first@example.test----pw----client----token----auto\n"
        second = "second@example.test----pw----client----token----auto\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pool.txt"
            path.write_text(first, encoding="utf-8")
            with patch.object(self.server.engine, "load_config", side_effect=self._load_for_path(path)):
                version = self.client.get("/api/mailboxes/outlook").json()["version"]
                saved = self.client.put("/api/mailboxes/outlook", json={"data": second, "version": version})
                self.assertEqual(saved.status_code, 200)
                self.assertNotEqual(saved.json()["version"], version)
                for payload in ({"data": first}, {"data": first, "version": version}):
                    self.assertEqual(self.client.put("/api/mailboxes/outlook", json=payload).status_code, 409)
                self.assertEqual(path.read_text(encoding="utf-8"), second)
            with patch.object(self.server.engine, "load_config", side_effect=self._load_for_path(Path(tmp) / "other.txt")):
                response = self.client.put("/api/mailboxes/outlook", json={"data": first, "version": saved.json()["version"]})
                self.assertEqual(response.status_code, 409)

    def test_path_change_preserves_existing_target_and_rolls_back_new_file(self):
        row = "sample@example.test----pw----client----token----auto\n"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            target = Path(tmp) / "target.txt"
            source.write_text(row, encoding="utf-8")
            target.write_bytes(b"existing target")
            with patch.object(self.server.engine, "load_config", side_effect=self._load_for_path(source)), patch.object(
                self.server.engine, "save_config", side_effect=self.server.engine.ConfigError("fixture failure")
            ) as save:
                version = self.client.get("/api/mailboxes/outlook").json()["version"]
                payload = {"data": row, "version": version, "path": str(target)}
                response = self.client.put("/api/mailboxes/outlook", json=payload)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(target.read_bytes(), b"existing target")
                save.assert_not_called()
                target.unlink()
                response = self.client.put("/api/mailboxes/outlook", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertFalse(target.exists())
                self.assertEqual(source.read_text(encoding="utf-8"), row)
                self.assertEqual(self.server.engine.config["outlook_accounts_file"], str(source))
                save.assert_called_once()

    def test_invalid_file_can_be_replaced_with_its_current_revision(self):
        row = "sample@example.test----pw----client----token----auto\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pool.txt"
            path.write_bytes(b"\xff")
            with patch.object(self.server.engine, "load_config", side_effect=self._load_for_path(path)):
                snapshot = self.client.get("/api/mailboxes/outlook").json()
                self.assertTrue(snapshot["load_error"])
                self.assertEqual(snapshot["data"], "")
                response = self.client.put("/api/mailboxes/outlook", json={"data": row, "version": snapshot["version"]})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(path.read_text(encoding="utf-8"), row)

    def test_health_api_returns_only_safe_status_and_no_store_headers(self):
        row = "u@example.com----pw----client----secret-refresh-token----auto\n"
        result = {
            "count": 1,
            "healthy": 1,
            "unhealthy": 0,
            "imap": 1,
            "graph": 1,
            "results": [
                {
                    "email": "u@example.com",
                    "mode": "auto",
                    "usable": True,
                    "imap": {"ok": True, "folders": ["INBOX"], "error": ""},
                    "graph": {"ok": True, "folders": ["inbox", "junkemail"], "error": ""},
                }
            ],
        }
        with patch(
            "outlook_mailbox_pool.probe_outlook_mailbox_pool_data",
            return_value=result,
        ) as probe:
            response = self.client.post("/api/mailboxes/outlook/test", json={"data": row})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(response.json()["healthy"], 1)
        self.assertNotIn("secret-refresh-token", repr(response.json()))
        probe.assert_called_once_with(row)

    def test_foreign_origin_is_rejected_for_pool_and_health(self):
        headers = {"Origin": "https://example.com"}
        response = self.client.get("/api/mailboxes/outlook", headers=headers)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        response = self.client.post(
            "/api/mailboxes/outlook/test",
            json={"data": "x"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_pool_update_and_health_are_rejected_while_job_runs(self):
        with self.server._job_lock:
            self.server._job_state["running"] = True
        response = self.client.put("/api/mailboxes/outlook", json={"data": "x"})
        self.assertEqual(response.status_code, 409)
        response = self.client.post("/api/mailboxes/outlook/test", json={"data": "x"})
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
