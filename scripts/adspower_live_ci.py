"""Fail-closed, read-only AdsPower Local API acceptance for an isolated CI runner.

No profile or browser operations. Never print vendor responses or credentials.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_MAX_BYTES = 2 * 1024 * 1024
_DENIAL_WORDS = ("api key mismatch", "authentication failed",
                 "invalid api key", "api key is required")


class AcceptanceError(Exception):
    pass


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _profile_catalog(port, credential):
    """Access the loopback-only read endpoint; discard private response fields."""
    headers = {"Content-Type": "application/json"}
    if credential is not None:
        headers["Authorization"] = "Bearer " + credential
    request = Request(
        "http://127.0.0.1:{}/api/v2/browser-profile/list".format(port),
        data=b'{"page":1,"limit":1}',
        headers=headers,
        method="POST",
    )
    opener = build_opener(ProxyHandler({}), _NoRedirects())
    try:
        with opener.open(request, timeout=8) as response:
            status = response.status
            raw = response.read(_MAX_BYTES + 1)
    except HTTPError as exc:
        if exc.code in (401, 403):
            return exc.code, None
        raise AcceptanceError("unexpected_http_status") from None
    except (URLError, TimeoutError, OSError):
        raise AcceptanceError("local_api_unreachable") from None
    if len(raw) > _MAX_BYTES:
        raise AcceptanceError("response_too_large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise AcceptanceError("invalid_json") from None
    if not isinstance(data, dict):
        raise AcceptanceError("invalid_response")
    return status, data


def _is_denied(status, data):
    if status in (401, 403):
        return True
    if status != 200 or not isinstance(data, dict):
        return False
    code = data.get("code")
    message = data.get("msg")
    return (
        type(code) is int and code != 0
        and isinstance(message, str)
        and any(word in message.lower() for word in _DENIAL_WORDS)
    )


def _is_valid_readonly_response(status, data):
    return (
        status == 200 and isinstance(data, dict)
        and type(data.get("code")) is int and data["code"] == 0
        and isinstance(data.get("data"), dict)
        and isinstance(data["data"].get("list"), list)
    )


def verify(port, key, request_fn=_profile_catalog, pause=time.sleep):
    """Require both negative controls to fail and the positive control to pass."""
    if not key or not key.strip():
        raise AcceptanceError("missing_github_environment_secret")
    if not isinstance(port, int) or not 1024 <= port <= 65535:
        raise AcceptanceError("invalid_port")
    invalid_key = secrets.token_hex(24)
    if invalid_key == key:
        raise AcceptanceError("invalid_negative_control")
    for credential in (None, invalid_key):
        status, data = request_fn(port, credential)
        if not _is_denied(status, data):
            if _is_valid_readonly_response(status, data):
                raise AcceptanceError("authentication_not_enforced")
            raise AcceptanceError("authentication_unverified")
        pause(1.1)
    status, data = request_fn(port, key)
    if not _is_valid_readonly_response(status, data):
        raise AcceptanceError("valid_credential_not_accepted")


def classify_start_log(filename):
    """Return a fixed label; do not expose any part of vendor log text."""
    try:
        data = Path(filename).read_text(encoding="utf-8", errors="replace").upper()
    except OSError:
        return "vendor_start_failed"
    if "ERROR - INVALID" in data or "AUTHENTICATION FAILED" in data or "1001" in data:
        return "vendor_authentication_rejected_or_unverified"
    if any(word in data for word in ("ECONNRESET", "ENOTFOUND", "ETIMEDOUT", "ENETUNREACH", "EAI_AGAIN")):
        return "vendor_network_failure"
    if any(word in data for word in ("CERT_HAS_EXPIRED", "SELF_SIGNED_CERT", "UNABLE_TO_VERIFY")):
        return "vendor_tls_certificate_failure"
    return "vendor_start_unverified"


def main():
    parser = argparse.ArgumentParser(description="Read-only AdsPower CI diagnostics")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    error = commands.add_parser("classify")
    error.add_argument("filename")
    args = parser.parse_args()
    if args.command == "classify":
        print("AdsPower CLI diagnostics: " + classify_start_log(args.filename))
        return 0
    try:
        port = int(os.environ.get("ADS_ACCEPTANCE_PORT", "50327"))
        verify(port, os.environ.get("ADS_API_KEY", ""))
    except (AcceptanceError, ValueError) as exc:
        code = str(exc) if isinstance(exc, AcceptanceError) else "invalid_port"
        print("AdsPower live acceptance: FAILED (" + code + ")")
        return 1
    print("AdsPower live acceptance: PASS (local API enforces credentials on read-only profile catalog)")
    print("Cloud login and browser-kernel readiness are NOT verified by this test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
