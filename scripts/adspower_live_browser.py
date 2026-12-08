"""Opt-in, single-profile AdsPower browser acceptance on an owned data: page.

Runs only on an ephemeral, manually authorized CI runner. Never echoes secrets,
profile metadata, vendor command output or a Chrome DevTools WebSocket URL.
It does not perform registrations or navigate third-party sites.
"""
import json
import os
import re
import subprocess
import time

_PROFILE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\\Z")
_CDP_URL = re.compile(
    r"ws://127\\.0\\.0\\.1:(\\d{2,5})/devtools/browser/[A-Za-z0-9-]+\\Z"
)
_MAX_OUTPUT = 2 * 1024 * 1024


class BrowserSmokeError(Exception):
    pass


def _objects(text):
    if len(text) > _MAX_OUTPUT:
        raise BrowserSmokeError("vendor_response_too_large")
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            data, _ = decoder.raw_decode(text[index:])
        except ValueError:
            continue
        if isinstance(data, dict):
            yield data


def _find(text, predicate):
    for item in _objects(text):
        if predicate(item):
            return item
    raise BrowserSmokeError("vendor_response_unverified")


def _cli(command, params=None, timeout=45):
    args = ["ads", command]
    if params is not None:
        # Official CLI profile shorthand is a bare ID; API body commands use JSON.
        args.append(params if isinstance(params, str) else
                    json.dumps(params, separators=(",", ":")))
    try:
        result = subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, text=True, timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise BrowserSmokeError("vendor_command_timed_out") from None
    except OSError:
        raise BrowserSmokeError("vendor_command_unavailable") from None
    if result.returncode:
        raise BrowserSmokeError("vendor_command_failed")
    return result.stdout


def _profile_exists(profile_id, invoke=_cli):
    output = invoke("get-browser-list", {
        "profile_id": [profile_id], "page": 1, "limit": 1
    }, timeout=35)
    catalog = _find(output, lambda data: isinstance(data.get("list"), list))
    return any(
        isinstance(p, dict)
        and (p.get("profile_id") == profile_id or p.get("user_id") == profile_id)
        for p in catalog["list"]
    )


def _profile_status(profile_id, invoke=_cli):
    output = invoke("get-browser-active", profile_id, timeout=30)
    data = _find(output, lambda item: item.get("status") in ("Active", "Inactive"))
    return data["status"]


def _ws_address(output):
    payload = _find(output, lambda value: isinstance(value.get("ws"), dict))
    address = payload["ws"].get("puppeteer")
    matched = _CDP_URL.fullmatch(address) if isinstance(address, str) else None
    if matched is None or not 1024 <= int(matched.group(1)) <= 65535:
        raise BrowserSmokeError("invalid_or_nonlocal_cdp")
    return address


def _verify_data_page(ws):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.connect_over_cdp(ws, timeout=20000)
            if not browser.contexts:
                raise BrowserSmokeError("no_browser_context")
            page = browser.contexts[0].new_page()
            try:
                page.goto(
                    "data:text/html,<title>AdsPower%20Owned%20Smoke</title>"
                    "<h1 id='smoke'>Authorized%20Test</h1>",
                    wait_until="load", timeout=15000,
                )
                if page.locator("#smoke").inner_text() != "Authorized Test":
                    raise BrowserSmokeError("owned_page_not_verified")
            finally:
                page.close()
    except BrowserSmokeError:
        raise
    except Exception:
        raise BrowserSmokeError("cdp_or_page_unavailable") from None


def _download_kernel(version, invoke=_cli):
    if not re.fullmatch(r"[0-9]{2,3}", version):
        raise BrowserSmokeError("invalid_kernel_version")
    output = invoke("download-kernel", {
        "kernel_type": "Chrome", "kernel_version": version
    }, timeout=900)
    results = [item for item in _objects(output)
               if item.get("status") in
               ("completed", "failed", "downloading", "installing", "pending")]
    if not results or results[-1].get("status") != "completed":
        raise BrowserSmokeError("kernel_installation_unverified")


def run_smoke(profile_id, kernel_version="", install_kernel=False,
              invoke=_cli, check_page=_verify_data_page, pause=time.sleep):
    """Operate only a single explicitly selected existing profile."""
    if not isinstance(profile_id, str) or not _PROFILE_ID.fullmatch(profile_id):
        raise BrowserSmokeError("missing_or_invalid_selected_profile")
    if install_kernel and not kernel_version:
        raise BrowserSmokeError("kernel_version_required")
    if not _profile_exists(profile_id, invoke=invoke):
        raise BrowserSmokeError("profile_not_found")
    pause(1.1)
    if _profile_status(profile_id, invoke=invoke) != "Inactive":
        raise BrowserSmokeError("profile_already_open")
    if install_kernel:
        pause(1.1)
        _download_kernel(kernel_version, invoke=invoke)
    pause(1.1)
    started = False
    try:
        # If the vendor command reports partial failure after opening, cleanup
        # still targets only the explicitly selected profile.
        started = True
        output = invoke("open-browser", {
            "profile_id": profile_id, "headless": "1",
            "ip_tab": "0", "proxy_detection": "0",
            "last_opened_tabs": "0", "password_filling": "0",
            "password_saving": "0",
        }, timeout=120)
        ws = _ws_address(output)
        check_page(ws)
    finally:
        if started:
            try:
                pause(1.1)
                invoke("close-browser", profile_id, timeout=60)
                pause(1.1)
                if _profile_status(profile_id, invoke=invoke) != "Inactive":
                    raise BrowserSmokeError("profile_not_closed")
            except Exception:
                raise BrowserSmokeError("profile_cleanup_unverified") from None


def main():
    selected = os.environ.get("ADS_ACCEPTANCE_PROFILE_ID", "")
    version = os.environ.get("ADS_ACCEPTANCE_KERNEL_VERSION", "")
    install = os.environ.get("ADS_ACCEPTANCE_DOWNLOAD_KERNEL", "") == "true"
    try:
        run_smoke(selected, kernel_version=version, install_kernel=install)
    except BrowserSmokeError as exc:
        print("Owned browser/CDP smoke: FAILED (" + str(exc) + ")")
        return 1
    print("Owned browser/CDP smoke: PASS (one selected profile, one data: page, profile closed)")
    print("This does not verify third-party automation or vendor per-request API authentication.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
