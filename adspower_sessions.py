"""Explicit, durable control of manually selected AdsPower browser sessions.

The official CLI is the only browser lifecycle controller. This module records
which profiles this service actually opened; it will never close an unrelated
profile. It does not navigate websites, alter fingerprints, or run registrations.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
import time

import adspower_runtime_process as runtime
from adspower_runtime import PROFILE_ID, selected_profile_ids


class SessionError(runtime.ProcessError):
    pass


def _enabled(config):
    if not config.get("adspower_enabled") or not (
        config.get("adspower_managed_cli_sessions")
        or config.get("adspower_managed_cli_registration")
    ):
        raise SessionError("managed_sessions_disabled")


def _sessions_enabled(config):
    if not config.get("adspower_enabled") or not config.get("adspower_managed_cli_sessions"):
        raise SessionError("managed_sessions_disabled")


def _paths():
    home = runtime.runtime_home()
    return home / "managed-profiles.json", home / ".managed-profiles.lock"


@contextmanager
def _file_guard():
    """Serialize profile mutations and vendor shutdown across processes."""
    import fcntl
    home = runtime.runtime_home()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (home.is_symlink() or home.stat().st_uid != os.getuid()
            or home.stat().st_mode & 0o077):
        raise SessionError("managed_session_state_unverified")
    _, lock_path = _paths()
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+") as lock:
            if lock_path.stat().st_uid != os.getuid() or lock_path.stat().st_mode & 0o077:
                raise SessionError("managed_session_state_unverified")
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield
    except OSError as exc:
        raise SessionError("managed_session_state_unverified") from exc


@contextmanager
def _session_guard():
    """Require ownership of this CLI and serialize its browser actions."""
    with runtime._lifecycle_lock:
        with _file_guard():
            # Ownership must be attested AFTER obtaining the cross-worker
            # lock: a different worker could have stopped/restarted the CLI
            # while this caller was waiting for the file lease.
            runtime._verified_managed_cli()
            pid = runtime._owned_vendor_pid()
            if pid is None:
                raise SessionError("runtime_ownership_unverified")
            state_path, _ = _paths()
            yield state_path, pid


def _read(path, pid):
    if not path.exists() and not path.is_symlink():
        return {"runtime_pid": pid, "profiles": []}
    try:
        info = path.lstat()
        if (path.is_symlink() or not path.is_file() or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_size > 16384):
            raise SessionError("managed_session_state_unverified")
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        raise SessionError("managed_session_state_unverified") from exc
    if (not isinstance(state, dict) or type(state.get("runtime_pid")) is not int
            or not isinstance(state.get("profiles"), list)
            or any(type(p) is not str or not PROFILE_ID.fullmatch(p)
                   for p in state["profiles"])
            or len(state["profiles"]) != len(set(state["profiles"]))):
        raise SessionError("managed_session_state_unverified")
    if state["runtime_pid"] != pid:
        # A previous CLI process cannot authorize closing profiles in a new one.
        # The old record is only reset after every recorded profile is inactive.
        for profile in state["profiles"]:
            if _active(profile) != "Inactive":
                raise SessionError("managed_session_owner_changed")
        fresh = {"runtime_pid": pid, "profiles": []}
        _write(path, fresh)
        return fresh
    return state


def _write(path, state):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=path.parent, prefix=".managed-",
                                         delete=False) as handle:
            temp = Path(handle.name)
            os.fchmod(handle.fileno(), 0o600)
            json.dump(state, handle, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except OSError as exc:
        raise SessionError("managed_session_state_unverified") from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _active(profile_id):
    output = runtime._cli("get-browser-active", timeout=25, args=(profile_id,))
    value = runtime._last_cli_object_with(output, "status").get("status")
    if value not in ("Active", "Inactive"):
        raise SessionError("browser_status_unverified")
    return value


def _reconcile(path, state):
    alive = [profile for profile in state["profiles"] if _active(profile) == "Active"]
    if len(alive) != len(state["profiles"]):
        state["profiles"] = alive
        _write(path, state)
    return state


def _closed(profile_id):
    runtime._cli("close-browser", timeout=40, args=(profile_id,))
    for attempt in range(5):
        if _active(profile_id) == "Inactive":
            return
        if attempt != 4:
            time.sleep(0.4)
    raise SessionError("browser_cleanup_failed")


def list_managed_sessions(config):
    _enabled(config)
    with _session_guard() as (path, pid):
        state = _reconcile(path, _read(path, pid))
        return {
            "profiles": sorted(state["profiles"]),
            "selected": selected_profile_ids(config),
            "capacity": config["adspower_active_limit"],
            "count": len(state["profiles"]),
            "access_model": "managed_cli_local_process",
            "authenticated": None,
        }


def start_managed_profile(profile_id, config):
    _sessions_enabled(config)
    if type(profile_id) is not str or not PROFILE_ID.fullmatch(profile_id):
        raise SessionError("invalid_profile_id")
    if profile_id not in selected_profile_ids(config):
        raise SessionError("profile_not_selected")
    with _session_guard() as (path, pid):
        state = _reconcile(path, _read(path, pid))
        if profile_id in state["profiles"]:
            raise SessionError("profile_already_managed")
        if len(state["profiles"]) >= config["adspower_active_limit"]:
            raise SessionError("managed_profile_capacity_reached")
        if _active(profile_id) != "Inactive":
            raise SessionError("profile_already_open")

        # Persist intent before invoking a vendor command that may time out
        # after the browser was actually opened. If cleanup fails, this record
        # is retained so a later stop can safely recover the owned profile.
        state["profiles"].append(profile_id)
        _write(path, state)
        launched = False
        try:
            launched = True
            response = runtime._cli("open-browser", timeout=120, args=(
                json.dumps({"profile_id": profile_id, "headless": "1",
                            "ip_tab": "0", "proxy_detection": "0",
                            "last_opened_tabs": "0", "password_filling": "0",
                            "password_saving": "0"}, separators=(",", ":")),))
            runtime._cli_browser_ws(response)
            if _active(profile_id) != "Active":
                raise SessionError("browser_status_unverified")
            return {"profile_id": profile_id, "status": "running",
                    "count": len(state["profiles"]),
                    "access_model": "managed_cli_local_process",
                    "authenticated": None}
        except Exception:
            if launched:
                try:
                    _closed(profile_id)
                except (runtime.ProcessError, SessionError) as exc:
                    # Keep the on-disk claim if the profile may still run.
                    raise SessionError("browser_cleanup_failed") from exc
            state["profiles"].remove(profile_id)
            _write(path, state)
            raise


def stop_managed_profile(profile_id, config):
    _enabled(config)
    if type(profile_id) is not str or not PROFILE_ID.fullmatch(profile_id):
        raise SessionError("invalid_profile_id")
    with _session_guard() as (path, pid):
        state = _read(path, pid)
        if profile_id not in state["profiles"]:
            raise SessionError("profile_not_managed")
        if _active(profile_id) == "Active":
            _closed(profile_id)
        state["profiles"].remove(profile_id)
        _write(path, state)
        return {"profile_id": profile_id, "status": "stopped",
                "count": len(state["profiles"]),
                "access_model": "managed_cli_local_process",
                "authenticated": None}


@contextmanager
def coordinate_cli_lifecycle():
    """Serialize official CLI start and stop with managed profile leases."""
    if os.name != "posix" or not Path("/proc").is_dir():
        yield
        return
    with _file_guard():
        yield


@contextmanager
def prevent_cli_stop_with_open_profiles():
    """Hold the same cross-process lease lock until CLI shutdown finishes."""
    if os.name != "posix" or not Path("/proc").is_dir():
        yield
        return
    with coordinate_cli_lifecycle():
        assert_no_managed_profiles()
        yield


def assert_no_managed_profiles():
    """Used inside the session file lock, before stopping the CLI."""
    path, _ = _paths()
    if not path.exists() and not path.is_symlink():
        return
    if path.is_symlink():
        raise SessionError("managed_session_state_unverified")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        raise SessionError("managed_session_state_unverified") from exc
    if not isinstance(state, dict) or not isinstance(state.get("profiles"), list):
        raise SessionError("managed_session_state_unverified")
    if state["profiles"]:
        raise SessionError("managed_profiles_still_open")
