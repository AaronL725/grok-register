"""Bridge selected Fingerprint profiles into the registration browser lifecycle."""
from contextlib import contextmanager
import os
from pathlib import Path
import threading
import time


class RegistrationProfileError(RuntimeError):
    def __init__(self, status):
        self.status = str(status)
        super().__init__(self.status)


class RegistrationProfileScheduler:
    """Round-robin, bounded leases for existing browser profiles."""

    def __init__(self):
        self._condition = threading.Condition()
        self._active = set()
        self._cursor = 0

    @contextmanager
    def reserve(self, profile_ids, capacity, cancel_callback=None, excluded=()):
        profiles = tuple(dict.fromkeys(str(item) for item in profile_ids if item))
        if not profiles:
            raise RegistrationProfileError("profile_not_selected")
        limit = max(1, min(int(capacity), len(profiles)))
        blocked = {str(item) for item in excluded if item}
        if blocked.issuperset(profiles):
            raise RegistrationProfileError("profile_capacity_unavailable")

        selected = None
        while selected is None:
            if cancel_callback is not None and cancel_callback():
                raise RegistrationProfileError("profile_schedule_cancelled")
            with self._condition:
                if len(self._active) < limit:
                    for offset in range(len(profiles)):
                        index = (self._cursor + offset) % len(profiles)
                        candidate = profiles[index]
                        if candidate not in self._active and candidate not in blocked:
                            self._active.add(candidate)
                            self._cursor = (index + 1) % len(profiles)
                            selected = candidate
                            break
                if selected is None:
                    self._condition.wait(0.2)
        try:
            yield selected
        finally:
            with self._condition:
                self._active.discard(selected)
                self._condition.notify_all()

    def busy(self):
        with self._condition:
            return sorted(self._active)


def enabled(config):
    return bool(config.get("adspower_managed_cli_registration"))


def validate_runtime(config):
    """Fail before starting a batch when the managed CLI cannot own a profile."""
    if not enabled(config):
        return
    if not config.get("adspower_enabled"):
        raise RegistrationProfileError("adspower_disabled")
    from adspower_runtime import selected_profile_ids

    if not selected_profile_ids(config):
        raise RegistrationProfileError("profile_not_selected")
    if os.name != "posix" or not Path("/proc").is_dir():
        raise RegistrationProfileError("managed_cli_platform_unavailable")
    from adspower_runtime_process import ProcessError, _verified_managed_cli

    try:
        _verified_managed_cli()
    except ProcessError as exc:
        raise RegistrationProfileError(exc.status) from exc
    except Exception as exc:
        raise RegistrationProfileError("runtime_ownership_unverified") from exc


def _clear_origin_state(browser):
    """Clear registration-site state without deleting unrelated profile cookies."""
    if browser is None:
        return
    tabs = browser.get_tabs()
    page = tabs[-1] if tabs else browser.new_tab()
    for origin in ("https://accounts.x.ai", "https://auth.x.ai", "https://grok.com"):
        page.run_cdp(
            "Storage.clearDataForOrigin", origin=origin, storageTypes="all"
        )
    for cookie in browser.cookies(all_info=True):
        if not isinstance(cookie, dict):
            continue
        name = str(cookie.get("name") or "")
        domain = str(cookie.get("domain") or "")
        normalized = domain.lstrip(".").lower()
        if not name or not (
            normalized == "x.ai" or normalized.endswith(".x.ai")
            or normalized == "grok.com" or normalized.endswith(".grok.com")
        ):
            continue
        page.run_cdp(
            "Network.deleteCookies", name=name, domain=domain,
            path=str(cookie.get("path") or "/"),
        )


class ManagedRegistrationSession:
    """Own one vendor profile for exactly one account attempt."""

    def __init__(self, profile_ids, capacity, config, log_callback=None,
                 cancel_callback=None, excluded=()):
        self.profile_ids = tuple(profile_ids)
        self.capacity = capacity
        self.profile_id = None
        self.config = config
        self.log = log_callback
        self.cancel = cancel_callback
        self.excluded = set(excluded)
        self.browser = None
        self._context = None
        self._reservation = None
        self._closed = False
        self._cleanup_error = None

    def start(self):
        from adspower_runtime_process import registration_managed_browser

        self._reservation = scheduler.reserve(
            self.profile_ids, self.capacity,
            cancel_callback=self.cancel, excluded=self.excluded,
        )
        self.profile_id = self._reservation.__enter__()
        try:
            self._context = registration_managed_browser(self.profile_id, self.config)
            self.browser = self._context.__enter__()
        except Exception:
            self._release_reservation()
            raise
        try:
            _clear_origin_state(self.browser)
        except Exception:
            self.close()
            raise
        return self

    def close(self):
        if self._closed:
            return
        if self._cleanup_error is not None:
            raise self._cleanup_error
        try:
            _clear_origin_state(self.browser)
        except Exception as exc:
            if self.log:
                self.log("[Debug] AdsPower 环境站点状态清理失败: %s" % exc)
        try:
            self._context.__exit__(None, None, None)
        except Exception as exc:
            self._cleanup_error = RegistrationProfileError("browser_cleanup_failed")
            self._release_reservation()
            raise self._cleanup_error from exc
        self._closed = True
        self.browser = None
        self._release_reservation()

    def _release_reservation(self):
        if self._reservation is None:
            return
        reservation = self._reservation
        self._reservation = None
        reservation.__exit__(None, None, None)


scheduler = RegistrationProfileScheduler()


def open_registration_browser(config, log_callback=None, cancel_callback=None):
    """Reserve one selected profile and return its connected browser session."""
    from adspower_runtime import selected_profile_ids
    from adspower_runtime_process import ProcessError

    if not enabled(config) or not config.get("adspower_enabled"):
        raise RegistrationProfileError("adspower_disabled")
    profiles = selected_profile_ids(config)
    if not profiles:
        raise RegistrationProfileError("profile_not_selected")
    capacity = int(config.get("adspower_active_limit", 1) or 1)
    excluded = set()
    capacity_wait_logged = False

    while True:
        session = ManagedRegistrationSession(
            profiles, capacity, config, log_callback,
            cancel_callback=cancel_callback, excluded=excluded,
        )
        try:
            session.start()
        except ProcessError as exc:
            if exc.status in ("profile_already_open", "profile_already_managed"):
                excluded.add(session.profile_id)
                if log_callback:
                    log_callback(
                        "[!] AdsPower 环境 %s 已被占用，尝试下一个已选环境"
                        % session.profile_id
                    )
                continue
            if exc.status == "managed_profile_capacity_reached":
                if log_callback and not capacity_wait_logged:
                    log_callback("[*] AdsPower 活跃环境已达到上限，等待空闲环境")
                    capacity_wait_logged = True
                time.sleep(0.5)
                continue
            raise RegistrationProfileError(exc.status) from exc
        except Exception as exc:
            if isinstance(exc, RegistrationProfileError):
                raise
            raise RegistrationProfileError("browser_page_unverified") from exc
        if log_callback:
            log_callback("[*] AdsPower 指纹环境已租用: %s" % session.profile_id)
        return session
