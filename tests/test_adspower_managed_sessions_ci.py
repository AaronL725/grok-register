import os
import unittest
from unittest.mock import Mock, patch

from scripts import adspower_managed_sessions_ci as live


class ProjectSessionLiveAcceptanceTests(unittest.TestCase):
    def test_validated_single_profile_is_started_checked_and_closed(self):
        profile = "private-test-profile"
        inactive = {"profiles": [], "count": 0,
                    "access_model": "managed_cli_local_process"}
        active = {"profiles": [profile], "count": 1,
                  "access_model": "managed_cli_local_process"}
        with patch.dict(os.environ, {
            "ADS_ACCEPTANCE_PROFILE_ID": profile,
            "ADS_API_KEY": "test-only-value",
        }), patch.object(live, "_configure_official_cli"), patch.object(
            live, "list_managed_sessions",
            side_effect=[inactive, active, active, inactive]
        ) as listing, patch.object(live, "_active",
                                 side_effect=["Inactive", "Active", "Inactive"]), patch.object(
            live, "start_managed_profile", return_value={"status": "running"}
        ) as start, patch.object(live, "stop_managed_profile") as stop:
            live.run_once()
        self.assertEqual(listing.call_count, 4)
        start.assert_called_once()
        self.assertEqual(start.call_args.args[0], profile)
        stop.assert_called_once()
        self.assertEqual(stop.call_args.args[0], profile)

    def test_preexisting_profile_is_never_closed(self):
        profile = "private-test-profile"
        with patch.dict(os.environ, {
            "ADS_ACCEPTANCE_PROFILE_ID": profile,
            "ADS_API_KEY": "test-only-value",
        }), patch.object(live, "_configure_official_cli"), patch.object(
            live, "list_managed_sessions",
            return_value={"profiles": [], "count": 0}
        ), patch.object(live, "_active", return_value="Active"), patch.object(
            live, "start_managed_profile"
        ) as start, patch.object(live, "stop_managed_profile") as stop:
            with self.assertRaises(live.LiveSessionError):
                live.run_once()
        start.assert_not_called()
        stop.assert_not_called()

    def test_open_failure_with_durable_claim_is_closed(self):
        profile = "private-test-profile"
        inactive = {"profiles": [], "count": 0}
        active = {"profiles": [profile], "count": 1}
        with patch.dict(os.environ, {
            "ADS_ACCEPTANCE_PROFILE_ID": profile,
            "ADS_API_KEY": "test-only-value",
        }), patch.object(live, "_configure_official_cli"), patch.object(
            live, "list_managed_sessions",
            side_effect=[inactive, active]
        ), patch.object(live, "_active", return_value="Inactive"), patch.object(
            live, "start_managed_profile",
            side_effect=RuntimeError("simulated failure after launch")
        ), patch.object(live, "stop_managed_profile") as stop:
            with self.assertRaises(live.LiveSessionError) as failure:
                live.run_once()
        self.assertEqual(str(failure.exception), "project_open_or_tracking_failed")
        stop.assert_called_once()

    def test_missing_key_or_invalid_profile_is_rejected_before_cli(self):
        for env in ({"ADS_ACCEPTANCE_PROFILE_ID": "valid", "ADS_API_KEY": ""},
                    {"ADS_ACCEPTANCE_PROFILE_ID": "../bad", "ADS_API_KEY": "test"}):
            with self.subTest(env=env), patch.dict(os.environ, env), patch.object(
                live, "_configure_official_cli"
            ) as setup:
                with self.assertRaises(live.LiveSessionError):
                    live.run_once()
                setup.assert_not_called()

    def test_output_does_not_echo_provider_secrets(self):
        with patch.dict(os.environ, {
            "ADS_ACCEPTANCE_RUN_PROJECT_SESSIONS": "true",
        }), patch.object(live, "run_once", side_effect=RuntimeError(
            "secret-key-with-profile-and-private-browser-data"
        )), patch("builtins.print") as output:
            self.assertEqual(live.main(), 1)
        self.assertEqual(output.call_args.args[0],
                         "Project managed sessions: FAILED (session_acceptance_failed)")


if __name__ == "__main__":
    unittest.main()
