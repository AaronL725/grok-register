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


if __name__ == "__main__":
    unittest.main()
