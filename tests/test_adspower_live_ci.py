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
        def fake_request(port, credential):
            return 200, {"code": 0, "data": {"list": [{"private": "hidden"}]}}
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "real-key", request_fn=fake_request, pause=lambda _: None)
        self.assertEqual(str(exc.exception), "authentication_not_enforced")
        self.assertNotIn("hidden", str(exc.exception))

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

    def test_no_secret_fails_without_requests(self):
        called = []
        with self.assertRaises(ci.AcceptanceError) as exc:
            ci.verify(50327, "", request_fn=lambda *args: called.append(args))
        self.assertEqual(str(exc.exception), "missing_github_environment_secret")
        self.assertFalse(called)

    def test_sanitized_log_classification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vendor.log"
            path.write_text("SECRET_DATA=never-print-me\\nERROR - INVALID", encoding="utf-8")
            label = ci.classify_start_log(path)
            self.assertEqual(label, "vendor_authentication_rejected_or_unverified")
            self.assertNotIn("never-print-me", label)


if __name__ == "__main__":
    unittest.main()
