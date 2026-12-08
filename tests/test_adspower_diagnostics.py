import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app_config import ConfigError, validate_config_structure
from adspower_diagnostics import inspect_local_prerequisites


class AdsPowerDiagnosticsTests(unittest.TestCase):
    def test_legacy_config_defaults(self):
        config = validate_config_structure({})
        self.assertIs(config["adspower_enabled"], False)
        self.assertEqual(config["adspower_profile_limit"], 1)
        self.assertIsNone(config["adspower_account_quota"])

    def test_capacity_validation(self):
        config = validate_config_structure({
            "adspower_profile_limit": 12, "adspower_account_quota": 12,
        })
        self.assertEqual(config["adspower_profile_limit"], 12)
        for updates in (
            {"adspower_enabled": 1},
            {"adspower_profile_limit": 0},
            {"adspower_profile_limit": True},
            {"adspower_account_quota": 0},
            {"adspower_account_quota": ""},
            {"adspower_profile_limit": 13, "adspower_account_quota": 12},
            {"ADS_API_KEY": "secret"},
        ):
            with self.subTest(updates=updates), self.assertRaises(ConfigError):
                validate_config_structure(updates)

    def test_missing_cli_and_credentials(self):
        with patch("adspower_diagnostics.shutil.which", return_value=None), \
             patch.dict("os.environ", {}, clear=True):
            result = inspect_local_prerequisites()
        self.assertEqual(result["status"], "missing_dependency")
        self.assertIs(result["credentials_present"], False)

    def test_missing_key(self):
        with patch("adspower_diagnostics.shutil.which", return_value="/bin/adspower-browser"), \
             patch.dict("os.environ", {}, clear=True):
            result = inspect_local_prerequisites()
        self.assertEqual(result["status"], "missing_credentials")

    def test_present_does_not_mean_connected_and_never_returns_secret(self):
        with patch("adspower_diagnostics.shutil.which", return_value="/bin/adspower-browser"), \
             patch.dict("os.environ", {"ADS_API_KEY": "secret-example"}, clear=True):
            result = inspect_local_prerequisites()
        self.assertEqual(result["status"], "unverified")
        self.assertIn("尚未测试", result["message"])
        self.assertIs(result["credentials_present"], True)
        self.assertNotIn("secret-example", json.dumps(result))
        self.assertNotIn("/bin/adspower-browser", json.dumps(result))


    def test_real_path_lookup_does_not_execute_file(self):
        with TemporaryDirectory() as directory:
            executable = Path(directory) / "adspower-browser"
            executable.write_text("not an executable program", encoding="utf-8")
            executable.chmod(0o755)
            with patch.dict("os.environ", {"PATH": directory, "ADS_API_KEY": "test-only"}, clear=True):
                result = inspect_local_prerequisites()
        self.assertEqual(result["status"], "unverified")
        self.assertTrue(result["cli_present"])

    def test_preflight_disabled_does_not_inspect_cli(self):
        import preflight

        config = validate_config_structure({"cpa_export_enabled": False})
        with patch("adspower_diagnostics.inspect_local_prerequisites") as inspect:
            result = preflight.run_health_checks(config)
        inspect.assert_not_called()
        self.assertNotIn("adspower", {item["key"] for item in result["checks"]})

    def test_preflight_diagnostic_failure_is_optional_and_redacted(self):
        import preflight

        config = validate_config_structure({
            "adspower_enabled": True, "cpa_export_enabled": False,
        })
        with patch.dict("os.environ", {"ADS_API_KEY": "test-secret"}), patch(
            "adspower_diagnostics.inspect_local_prerequisites",
            side_effect=OSError("failed test-secret"),
        ):
            result = preflight.run_health_checks(config)
        check = next(item for item in result["checks"] if item["key"] == "adspower")
        self.assertEqual(check["status"], "WARN")
        self.assertFalse(check["required"])
        self.assertFalse(check["connection_tested"])
        self.assertNotIn("test-secret", json.dumps(result))

    def test_owned_browser_kernel_config_is_explicit_and_validated(self):
        cfg = validate_config_structure({})
        self.assertFalse(cfg["adspower_managed_cli_owned_page"])
        self.assertEqual(cfg["adspower_kernel_version"], "")
        cfg = validate_config_structure({"adspower_managed_cli_owned_page": True,
                                         "adspower_kernel_version": "157"})
        self.assertTrue(cfg["adspower_managed_cli_owned_page"])
        self.assertEqual(cfg["adspower_kernel_version"], "157")
        for bad in (157, "bad", "157;rm -rf", "1", "0000", None):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                validate_config_structure({"adspower_kernel_version": bad})



if __name__ == "__main__":
    unittest.main()
