"""Isolated, explicitly selected AdsPower profiles for owned-page smoke tests.

This is not connected to Grok Register's registration or reauthentication flows.
The Local API is accessed only over loopback, without proxy or redirects.
"""
from contextlib import contextmanager
import json
import os
import re
import secrets
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

PROFILE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_MIN_REQUEST_INTERVAL = 1.0
_api_lock = threading.Lock()
_last_api_request = 0.0


class RuntimeErrorLocal(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(status)


class _BlockRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def selected_profile_ids(config):
    raw = config.get("adspower_profile_ids", "")
    return [value.strip() for value in raw.split(",") if value.strip()]


class AdsPowerLocalApi:
    def __init__(self, api_key=None, port=None):
        self.api_key = api_key if api_key is not None else os.environ.get("ADS_API_KEY", "")
        raw_port = port if port is not None else os.environ.get("ADS_LOCAL_API_PORT")
        try:
            self.port = int(raw_port) if raw_port is not None else None
        except (TypeError, ValueError) as exc:
            raise RuntimeErrorLocal("invalid_port") from exc
        if self.port is not None and not 1024 <= self.port <= 65535:
            raise RuntimeErrorLocal("invalid_port")
        self.opener = build_opener(ProxyHandler({}), _BlockRedirects())

    def _get_port(self):
        if self.port is None:
            # CLI instances may bind a dynamic port. Discover it lazily, only
            # when a real API request occurs, instead of during construction.
            from adspower_runtime_process import ProcessError, status
            try:
                self.port = status().get("port", 50325)
            except ProcessError:
                self.port = 50325
        return self.port

    def _exchange(self, method, path, body, credential):
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"}
        if credential is not None:
            headers["Authorization"] = "Bearer " + credential
        request = Request(
            "http://127.0.0.1:" + str(self._get_port()) + path, data=payload,
            method=method, headers=headers,
        )
        global _last_api_request
        try:
            with _api_lock:
                delay = _MIN_REQUEST_INTERVAL - (time.monotonic() - _last_api_request)
                if delay > 0:
                    time.sleep(delay)
                _last_api_request = time.monotonic()
                with self.opener.open(request, timeout=6) as response:
                    raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            if exc.code in (401, 403):
                status = "authentication_failed"
            elif exc.code == 429:
                status = "rate_limited"
            else:
                status = "service_unavailable"
            raise RuntimeErrorLocal(status) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise RuntimeErrorLocal("service_unavailable") from exc
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise RuntimeErrorLocal("invalid_response")
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise RuntimeErrorLocal("invalid_response") from exc
        if not isinstance(data, dict):
            raise RuntimeErrorLocal("invalid_response")
        return data

    def _request(self, method, path, body=None):
        if not self.api_key.strip():
            raise RuntimeErrorLocal("missing_credentials")
        data = self._exchange(method, path, body, self.api_key)
        if data.get("code") not in (None, 0):
            raise RuntimeErrorLocal("vendor_rejected")
        return data

    def _checked_profile_list(self, page, limit):
        """Fail closed if the local catalog does not enforce API authentication.

        Negative controls are read-only, confined to loopback, rate limited
        and never returned to callers. A generic error is not evidence that
        a credential was rejected. This does not verify cloud authentication.
        """
        if not self.api_key.strip():
            raise RuntimeErrorLocal("missing_credentials")
        path = "/api/v2/browser-profile/list"
        probe = {"page": 1, "limit": 1}
        invalid = secrets.token_hex(24)
        if invalid == self.api_key:
            invalid = "invalid-test-credential"
        for credential in (None, invalid):
            try:
                response = self._exchange("POST", path, probe, credential)
            except RuntimeErrorLocal as exc:
                if exc.status == "authentication_failed":
                    continue
                raise
            if type(response.get("code")) is int and response["code"] == 0:
                raise RuntimeErrorLocal("authentication_not_enforced")
            message = response.get("msg")
            if (response.get("code") not in (None, 0)
                    and isinstance(message, str)
                    and any(reason in message.lower() for reason in (
                        "api key mismatch", "authentication failed",
                        "api key is required", "invalid api key",
                    ))):
                continue
            raise RuntimeErrorLocal("authentication_unverified")
        result = self._request("POST", path, {"page": page, "limit": limit})
        if type(result.get("code")) is not int or result["code"] != 0:
            raise RuntimeErrorLocal("authentication_unverified")
        data = result.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            raise RuntimeErrorLocal("invalid_response")
        return data

    def require_verified_authentication(self):
        # Discard the positive control as well; only the catalog result is
        # allowed to expose sanitized profile metadata.
        self._checked_profile_list(1, 1)

    def status(self):
        # A successful /status response alone does not prove profile API permissions.
        response = self._request("GET", "/status")
        return {"status": "reachable", "authenticated": None,
                "profile_permission": "not_checked",
                "message": "Runtime reachable; profile authorization not yet checked",
                "provider_code": response.get("code")}

    def profiles(self, page=1):
        if type(page) is not int or not 1 <= page <= 1000:
            raise RuntimeErrorLocal("invalid_page")
        data = self._checked_profile_list(page, 50)
        profiles = []
        for item in data["list"]:
            if not isinstance(item, dict):
                continue
            profile_id = item.get("profile_id")
            if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
                continue
            profiles.append({
                "profile_id": profile_id,
                "name": str(item.get("name") or "")[:100],
                "group_name": str(item.get("group_name") or "")[:80],
            })
        return {"profiles": profiles, "page": page, "count": len(profiles),
                "total": data.get("total") if type(data.get("total")) is int else None}

    def opened(self):
        data = self._request("GET", "/api/v1/browser/local-active").get("data")
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            raise RuntimeErrorLocal("invalid_response")
        return [
            item["user_id"] for item in data["list"]
            if isinstance(item, dict) and isinstance(item.get("user_id"), str)
            and PROFILE_ID.fullmatch(item["user_id"])
        ]

    def open_profile(self, profile_id):
        if not PROFILE_ID.fullmatch(profile_id):
            raise RuntimeErrorLocal("invalid_profile_id")
        result = self._request("POST", "/api/v2/browser-profile/start", {
            "profile_id": profile_id, "headless": "1",
            "ip_tab": "0", "last_opened_tabs": "0",
        })
        try:
            data = result.get("data")
            if not isinstance(data, dict):
                raise RuntimeErrorLocal("invalid_response")
            ws = data.get("ws")
            if not isinstance(ws, dict) or not isinstance(ws.get("puppeteer"), str):
                raise RuntimeErrorLocal("invalid_response")
            socket = ws["puppeteer"]
            # The debugging connection must remain local to the same runtime namespace.
            if not re.fullmatch(r"ws://127\.0\.0\.1:\d{2,5}/devtools/browser/[A-Za-z0-9-]+", socket):
                raise RuntimeErrorLocal("invalid_debug_address")
            return socket
        except RuntimeErrorLocal:
            # The vendor has already reported that the profile opened.
            # Close it even if the returned DevTools address is unusable.
            try:
                self.close_profile(profile_id)
            except RuntimeErrorLocal:
                pass
            raise

    def close_profile(self, profile_id):
        if not PROFILE_ID.fullmatch(profile_id):
            raise RuntimeErrorLocal("invalid_profile_id")
        self._request("POST", "/api/v2/browser-profile/stop", {"profile_id": profile_id})


class ProfileScheduler:
    """Mutual exclusion for human-selected existing profiles, with no rotation."""

    def __init__(self):
        self._lock = threading.Lock()
        self._active = set()

    @contextmanager
    def reserve(self, profile_id, permitted):
        if profile_id not in permitted or not PROFILE_ID.fullmatch(profile_id):
            raise RuntimeErrorLocal("profile_not_selected")
        with self._lock:
            if profile_id in self._active:
                raise RuntimeErrorLocal("profile_busy")
            self._active.add(profile_id)
        try:
            yield
        finally:
            with self._lock:
                self._active.remove(profile_id)

    def busy(self):
        with self._lock:
            return sorted(self._active)


scheduler = ProfileScheduler()


def smoke_owned_page(profile_id, config, api=None):
    """Open only a self-authored data page and close the profile on completion.

    This intentionally does not send registration requests or navigate to
    any third-party site. The browser kernel must already be installed.
    """
    if not config.get("adspower_enabled"):
        raise RuntimeErrorLocal("disabled")
    client = api if api is not None else AdsPowerLocalApi()
    with scheduler.reserve(profile_id, selected_profile_ids(config)):
        client.require_verified_authentication()
        if profile_id in client.opened():
            raise RuntimeErrorLocal("profile_already_open")
        ws = client.open_profile(profile_id)
        try:
            from DrissionPage import Chromium
            chromium = Chromium(ws)
            tab = chromium.new_tab()
            try:
                tab.get("data:text/html,<title>AdsPower%20Smoke</title><h1>Authorized%20Test</h1>")
                ok = "Authorized Test" in tab.html
                if not ok:
                    raise RuntimeErrorLocal("page_verification_failed")
                return {"ok": True, "profile_id": profile_id, "page": "self_authored_data_url"}
            finally:
                tab.close()
        finally:
            client.close_profile(profile_id)
