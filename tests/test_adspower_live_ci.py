import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import adspower_live_ci as ci


class LiveAcceptanceTests(unittest.TestCase):
    def test_denied_only_for_explicit_auth_errors(self):
        self.assertTrue(ci._is_denied(401, None))
        self.assertTrue(ci._is_denied(403, None))
        self.assertTrue(ci._is_denied(200, {"code": -1, "msg": "API Key mismatch. Please replace it"}))
        self.assertFalse(ci._is_denied(200, {"code": -1, "msg": "Internal error"}))
        self.assertFalse(ci._is_denied(200, {"code": 0, "msg": "Success"}))
        self.assertFalse(ci._is_denied(500, {"code": -1, "msg": "Invalid API key"}))

    def test_success_requires_profile_catalog_shape(self):
        self.assertTrue(ci._is_valid_readonly_response(200, {
            "code": 0, "data": {"list": []}
        }))
        self.assertFalse(ci._is_valid_readonly_response(200, {"code": 0}))
        self.assertFalse(ci._is_valid_readonly_response(200, {
            "code": False, "data": {"list": []}
        }))

    def test_negative_controls_and_positive_key(self):
        calls = []
        def fake_request(port, credential):
            calls.append((port, credential))
            if credential == "real-key":
                return 200, {"code": 0, "data": {"list": []}}
            return 200, {"code": -1, "msg": "API Key mismatch"}
        with patch.object(ci.secrets, "token_hex", return_value="wrong-key"):
            ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(calls, [
            (50327, None), (50327, "wrong-key"), (50327, "real-key")
        ])

    def test_unprotected_local_api_fails_closed(self):
        calls = []
        def fake_request(port, credential):
            calls.append(credential)
            return 200, {"code": 0, "data": {"list": [{"private": "hidden"}]}}
        with patch.object(ci.secrets, "token_hex", return_value="random-wrong-key"):
            with self.assertRaises(ci.AcceptanceError) as exc:
                ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "authentication_not_enforced")
        self.assertEqual(calls, [None, "random-wrong-key", "real-key"])
        self.assertEqual(exc.exception.controls, {
            "without_key": "accepted", "invalid_key": "accepted",
            "configured_key": "accepted",
        })
        self.assertNotIn("hidden", str(exc.exception))
        self.assertNotIn("real-key", str(exc.exception.controls))

    def test_generic_errors_do_not_count_as_denied(self):
        def fake_request(port, credential):
            return 200, {"code": -1, "msg": "Database busy"}
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "authentication_unverified")

    def test_bad_real_key_is_rejected(self):
        def fake_request(port, credential):
            return 401, None
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "valid_credential_not_accepted")

    def test_negative_controls_distinguish_bad_key_after_all_three_probes(self):
        seen = []
        def fake_request(port, credential):
            seen.append(credential)
            if credential is None:
                return 401, None
            return 200, {"code": -1, "msg": "API Key mismatch"}
        with patch.object(ci.secrets, "token_hex", return_value="random-wrong-key"):
            with self.assertRaises(ci.AcceptanceError) as exc:
                ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(seen, [None, "random-wrong-key", "real-key"])
        self.assertEqual(str(exc.exception), "valid_credential_not_accepted")
        self.assertEqual(exc.exception.controls, {
            "without_key": "denied", "invalid_key": "denied",
            "configured_key": "denied",
        })

    def test_unverified_positive_response_is_not_success(self):
        def fake_request(port, credential):
            if credential == "real-key":
                return 200, {"code": 0, "msg": "OK"}
            return 401, None
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "configured_access_unverified")

    def test_negative_controls_keep_one_request_per_second(self):
        delays = []
        def fake_request(port, credential):
            if credential == "real-key":
                return 200, {"code": 0, "data": {"list": []}}
            return 403, None
        ci.verify(50327, "real-key", request_fn=fake_request, pause=delays.append)
        self.assertEqual(delays, [1.1, 1.1])

    def test_no_secret_fails_without_requests(self):
        called = []
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "", request_fn=lambda *args: called.append(args))
        self.assertEqual(str(exc.exception), "missing_github_environment_secret")
        self.assertFalse(called)

    def test_official_cli_catalog_is_checked_without_exposing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private.txt"
            path.write_text(
                'Executing get-browser-list {"page":1}\\n'
                '{"list":[{"profile_id":"p1","password":"DO-NOT-LEAK"}],"total":1}',
                encoding="utf-8",
            )
            self.assertIsNone(ci.verify_official_cli_catalog(path))
            path.write_text('{"code":-1,"msg":"private-error"}', encoding="utf-8")
            with self.assertRaises(ci.AcceptanceError) as exc:
                ci.verify_official_cli_catalog(path)
            self.assertEqual(str(exc.exception), "cli_catalog_invalid_response")
            self.assertNotIn("private-error", str(exc.exception))

    def test_sanitized_log_classification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vendor.log"
            path.write_text("SECRET_DATA=never-print-me\\nERROR - INVALID", encoding="utf-8")
            label = ci.classify_start_log(path)
            self.assertEqual(label, "vendor_authentication_rejected_or_unverified")
            self.assertNotIn("never-print-me", label)


if __name__ == "__main__":
    unittest.main()
