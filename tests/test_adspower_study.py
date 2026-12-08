import contextlib
import io
import json
import unittest
from unittest.mock import patch

from scripts import adspower_study


class AdsPowerStudyTests(unittest.TestCase):
    def test_list_and_status_use_only_selected_runtime_adapter(self):
        output = io.StringIO()
        with patch.object(adspower_study, "load_config", return_value={"adspower_enabled": True}), patch.object(
            adspower_study, "AdsPowerLocalApi"
        ) as client, contextlib.redirect_stdout(output):
            client.return_value.profiles.return_value = {"profiles": [], "page": 1, "count": 0}
            self.assertEqual(adspower_study.main(["list"]), 0)
            client.return_value.profiles.assert_called_once_with(1)
        self.assertEqual(json.loads(output.getvalue())["count"], 0)

    def test_smoke_requires_confirmation_and_uses_stored_selection(self):
        cfg = {"adspower_enabled": True, "adspower_profile_ids": "p1"}
        with patch.object(adspower_study, "load_config", return_value=cfg), patch.object(
            adspower_study, "smoke_owned_page", return_value={
                "ok": True, "profile_id": "p1", "page": "self_authored_data_url"
            }
        ) as smoke:
            with self.assertRaises(SystemExit):
                adspower_study.main(["smoke", "p1"])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(adspower_study.main(["smoke", "p1", "--confirm"]), 0)
        smoke.assert_called_once_with("p1", cfg)


    def test_managed_cli_owned_page_smoke_stays_separate_from_http_api(self):
        cfg = {"adspower_enabled": True, "adspower_profile_ids": "p1",
               "adspower_managed_cli_owned_page": True}
        out = io.StringIO()
        with patch.object(adspower_study, "load_config", return_value=cfg), patch.object(
            adspower_study, "smoke_owned_page_via_managed_cli",
            return_value={"ok": True, "page": "self_authored_data_url"}
        ) as managed, patch.object(adspower_study, "smoke_owned_page") as raw, contextlib.redirect_stdout(out):
            self.assertEqual(adspower_study.main(["smoke", "p1", "--confirm"]), 0)
        managed.assert_called_once_with("p1", cfg)
        raw.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["page"], "self_authored_data_url")

    def test_managed_cli_kernel_requires_saved_version_and_confirmation(self):
        cfg = {"adspower_enabled": True, "adspower_kernel_version": "157",
               "adspower_managed_cli_owned_page": True}
        with patch.object(adspower_study, "load_config", return_value=cfg), patch.object(
            adspower_study, "install_chrome_kernel_confirmed",
            return_value={"installed": True, "kernel_type": "Chrome", "kernel_version": "157"}
        ) as kernel:
            with self.assertRaises(SystemExit):
                adspower_study.main(["kernel-install", "157"])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(adspower_study.main(["kernel-install", "157", "--confirm"]), 0)
        kernel.assert_called_once_with("157")



if __name__ == "__main__":
    unittest.main()
