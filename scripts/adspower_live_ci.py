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
    def __init__(self, status, controls=None):
        super().__init__(status)
        # Only fixed classifications, never provider payloads or secrets.
        self.controls = controls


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


def _classify_catalog_response(status, data):
    if _is_denied(status, data):
        return "denied"
    if _is_valid_readonly_response(status, data):
        return "accepted"
    return "unverified"


def verify(port, key, request_fn=_profile_catalog, pause=time.sleep):
    """Complete all three read-only controls, then fail closed if any is unsafe.

    In particular, the standalone runtime can accept missing authorization.
    An early abort hid whether the invalid and configured keys were also
    accepted, making subsequent vendor diagnosis unnecessarily ambiguous.
    """
    if not key or not key.strip():
        raise AcceptanceError("missing_github_environment_secret")
    if not isinstance(port, int) or not 1024 <= port <= 65535:
        raise AcceptanceError("invalid_port")
    invalid_key = secrets.token_hex(24)
    if invalid_key == key:
        raise AcceptanceError("invalid_negative_control")

    controls = {}
    probes = (
        ("without_key", None),
        ("invalid_key", invalid_key),
        ("configured_key", key),
    )
    for index, (name, credential) in enumerate(probes):
        try:
            status, data = request_fn(port, credential)
        except AcceptanceError as exc:
            # An unavailable local runtime is not an authentication result.
            if str(exc) == "local_api_unreachable":
                raise
            controls[name] = "unverified"
        else:
            controls[name] = _classify_catalog_response(status, data)
        if index < len(probes) - 1:
            pause(1.1)

    if controls["without_key"] == "accepted" or controls["invalid_key"] == "accepted":
        raise AcceptanceError("authentication_not_enforced", controls)
    if controls["without_key"] != "denied" or controls["invalid_key"] != "denied":
        raise AcceptanceError("authentication_unverified", controls)
    if controls["configured_key"] == "denied":
        raise AcceptanceError("valid_credential_not_accepted", controls)
    if controls["configured_key"] != "accepted":
        raise AcceptanceError("configured_access_unverified", controls)
    return controls



def verify_official_cli_catalog(filename):
    """Check the official CLI's data-only catalog output; emit no profile data."""
    try:
        raw = Path(filename).read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise AcceptanceError("cli_catalog_missing") from None
    if len(raw) > _MAX_BYTES:
        raise AcceptanceError("cli_catalog_too_large")
    decoder = json.JSONDecoder()
    for offset, character in enumerate(raw):
        if character != "{":
            continue
        try:
            payload, _ = decoder.raw_decode(raw[offset:])
        except ValueError:
            continue
        if isinstance(payload, dict) and isinstance(payload.get("list"), list):
            return
    raise AcceptanceError("cli_catalog_invalid_response")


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
    official = commands.add_parser("verify-cli-catalog")
    official.add_argument("filename")
    args = parser.parse_args()
    if args.command == "classify":
        print("AdsPower CLI diagnostics: " + classify_start_log(args.filename))
        return 0
    if args.command == "verify-cli-catalog":
        try:
            verify_official_cli_catalog(args.filename)
        except AcceptanceError as exc:
            print("Official CLI catalog: FAILED (" + str(exc) + ")")
            return 1
        print("Official CLI catalog: PASS (structured read-only response; private contents suppressed)")
        return 0
    try:
        port = int(os.environ.get("ADS_ACCEPTANCE_PORT", "50327"))
        verify(port, os.environ.get("ADS_API_KEY", ""))
    except (AcceptanceError, ValueError) as exc:
        code = str(exc) if isinstance(exc, AcceptanceError) else "invalid_port"
        if isinstance(exc, AcceptanceError) and exc.controls:
            controls = exc.controls
            print("Read-only controls: without_key={}, invalid_key={}, configured_key={}".format(
                controls["without_key"], controls["invalid_key"], controls["configured_key"]
            ))
        print("AdsPower live acceptance: FAILED (" + code + ")")
        return 1
    print("Read-only controls: without_key=denied, invalid_key=denied, configured_key=accepted")
    print("AdsPower live acceptance: PASS (local API enforces credentials on read-only profile catalog)")
    print("Cloud login and browser-kernel readiness are NOT verified by this test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
