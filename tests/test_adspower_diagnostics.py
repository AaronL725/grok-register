import json
import unittest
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
        self.assertIs(result["credentials_present"], True)
        self.assertNotIn("secret-example", json.dumps(result))
        self.assertNotIn("/bin/adspower-browser", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
