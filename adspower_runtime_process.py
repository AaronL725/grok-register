"""Private AdsPower CLI lifecycle, Chrome kernel and browser controls.

Vendor CLI owns browser launches; this module checks local process ownership
and loopback CDP endpoints before exposing a browser to an authorized caller.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

from adspower_installer import install_root, managed_binary


_lifecycle_lock = threading.Lock()
# Upstream adspower-browser CLI versions currently derive the state filename
# from MD5("1.0.0"). If that contract changes, fail closed rather than
# risk signaling an unrelated process.
_VENDOR_STATE_NAME = hashlib.md5(b"1.0.0").hexdigest()


class ProcessError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(status)


def runtime_home():
    return Path.home() / ".local" / "share" / "grok-register" / "adspower-runtime"


def _cli(command, timeout=15, args=()):
    binary = managed_binary()
    if not binary.is_file():
        raise ProcessError("cli_not_installed")
    home = runtime_home()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    home.chmod(0o700)
    # The independent Node runtime needs the same trusted local CA and proxy
    # configuration as the interactive shell, but never arbitrary NODE_OPTIONS.
    keep = {"PATH", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TZ",
            "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS",
            "NODE_USE_ENV_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
            "http_proxy", "https_proxy", "no_proxy"}
    env = {key: value for key, value in os.environ.items() if key in keep}
    if os.environ.get("ADS_API_KEY"):
        env["ADS_API_KEY"] = os.environ["ADS_API_KEY"]
    # The vendor accepts API_PORT at bootstrap (as used by our live CI).
    # Pass only a valid numeric port; never inherit arbitrary Node flags.
    port = os.environ.get("API_PORT")
    if port is not None:
        if not port.isdecimal() or not 1024 <= int(port) <= 65535:
            raise ProcessError("invalid_port")
        env["API_PORT"] = port
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home)
    env["XDG_DATA_HOME"] = str(home)
    try:
        result = subprocess.run(
            [str(binary), command, *args], cwd=home, env=env,
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProcessError("cli_timeout") from exc
    except OSError as exc:
        raise ProcessError("cli_launch_failed") from exc
    output = (result.stdout or "") + "\n" + (result.stderr or "")
    # The official CLI can emit a fatal START_API_SERVER_FAIL message and
    # explicitly exit(0). Check recognizable errors even on a zero exit code.
    if "ERROR - INVALID" in output and "ERROR - ERR" in output:
        raise ProcessError("cli_auth_or_login_rejected")
    if "SELF_SIGNED_CERT_IN_CHAIN" in output or "UNABLE_TO_VERIFY_LEAF_SIGNATURE" in output:
        raise ProcessError("cli_tls_certificate_error")
    if any(code in output for code in (
            "ETIMEDOUT", "ENOTFOUND", "EAI_AGAIN", "ECONNRESET", "ENETUNREACH")):
        raise ProcessError("cli_network_error")
    if result.returncode:
        raise ProcessError("cli_execution_failed")
    # Vendor logs can include secrets; do not return stdout to API callers.
    return result.stdout


def status():
    output = _cli("status")
    if "not running" in output or "not started" in output or "stopped" in output:
        return {"status": "stopped"}
    if "running at" in output:
        match = re.search(r"(?:local\.adspower\.net|127\.0\.0\.1):(\d{2,5})", output)
        if match and 1024 <= int(match.group(1)) <= 65535:
            return {"status": "running", "port": int(match.group(1))}
    return {"status": "unverified"}


def _is_managed_vendor_child(pid):
    """Confirm the actual Linux process is the CLI-managed runtime child."""
    try:
        args = (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
        # A filename passed to an unrelated process must not be enough to
        # classify it as the Node runtime launched by the official CLI.
        if not args or Path(os.fsdecode(args[0])).name not in {"node", "nodejs"}:
            return False
        managed_root = install_root().resolve()
        for arg in args:
            if not arg.endswith(b"/cwd/lib/main.min.js"):
                continue
            path = Path(os.fsdecode(arg))
            if path.is_absolute() and path.resolve().is_relative_to(managed_root):
                return True
    except (OSError, ValueError, TypeError):
        return False
    return False


def _owned_vendor_pid():
    """Find a live vendor child inside the managed CLI installation only.

    Never blindly trust the PID stored in the vendor's JSON: that PID may be
    stale or reused by an unrelated process. We deliberately do not return
    or log the contents of the vendor file (which can include the API key).
    """
    state_file = runtime_home() / ".adspowerCli" / _VENDOR_STATE_NAME
    try:
        if state_file.is_symlink() or not state_file.is_file() or state_file.stat().st_size > 16384:
            return None
        state = json.loads(state_file.read_text(encoding="utf-8"))
        raw_pid = state.get("pid") if isinstance(state, dict) else None
        if type(raw_pid) not in (int, str) or not str(raw_pid).isdigit():
            return None
        pid = int(raw_pid)
        if pid <= 1:
            return None
        if _is_managed_vendor_child(pid):
            return pid
    except (OSError, ValueError, TypeError, OverflowError):
        return None
    return None


def _clean_owned_vendor_child():
    """Ask the official CLI to stop *only* a verified managed leftover."""
    pid = _owned_vendor_pid()
    if pid is None:
        return False
    _cli("stop", timeout=30)
    # A missing PID file alone does not prove the detached child is gone.
    # SIGKILL and process reaping can lag slightly behind the vendor command.
    for _ in range(10):
        if not _is_managed_vendor_child(pid):
            return True
        time.sleep(0.1)
    raise ProcessError("runtime_cleanup_unverified")


def start_confirmed():
    with _lifecycle_lock:
        if not os.environ.get("ADS_API_KEY", "").strip():
            raise ProcessError("missing_credentials")
        from adspower_sessions import coordinate_cli_lifecycle
        with coordinate_cli_lifecycle():
            before = status()
            if before["status"] != "stopped":
                raise ProcessError("runtime_not_stopped")
            try:
                _cli("start", timeout=90)
            except ProcessError as exc:
                # The official CLI can exit while its detached Node child remains.
                # Only clean up a verified child from our isolated runtime HOME.
                try:
                    _clean_owned_vendor_child()
                except ProcessError:
                    raise ProcessError("runtime_cleanup_failed") from exc
                raise
            after = status()
            if after["status"] != "running":
                try:
                    _clean_owned_vendor_child()
                except ProcessError as exc:
                    raise ProcessError("runtime_cleanup_failed") from exc
                raise ProcessError("runtime_start_unverified")
            return after


def stop_confirmed():
    with _lifecycle_lock:
        from adspower_sessions import prevent_cli_stop_with_open_profiles
        with prevent_cli_stop_with_open_profiles():
            before = status()
            if before["status"] != "running":
                if before["status"] not in {"stopped", "unverified"} or not _clean_owned_vendor_child():
                    raise ProcessError("runtime_not_running")
            else:
                _cli("stop", timeout=30)
            after = status()
            if after["status"] != "stopped" or _owned_vendor_pid() is not None:
                raise ProcessError("runtime_stop_unverified")
            return after


def _verified_managed_cli():
    """Require this service user's isolated official CLI runtime, not any port.

    This is *local process attestation*, NOT per-request API Key enforcement.
    No external desktop process, sidecar or unknown process is trusted here.
    """
    if os.name != "posix" or not Path("/proc").is_dir():
        raise ProcessError("runtime_ownership_unverified")
    home = runtime_home()
    try:
        if (home.is_symlink() or not home.is_dir()
                or home.stat().st_mode & 0o077):
            raise ProcessError("runtime_ownership_unverified")
    except OSError as exc:
        raise ProcessError("runtime_ownership_unverified") from exc
    current = status()
    if current.get("status") != "running":
        raise ProcessError("runtime_not_running")
    pid = _owned_vendor_pid()
    if pid is None:
        raise ProcessError("runtime_ownership_unverified")
    try:
        if (Path("/proc") / str(pid)).stat().st_uid != os.getuid():
            raise ProcessError("runtime_ownership_unverified")
        state_path = home / ".adspowerCli" / _VENDOR_STATE_NAME
        state = json.loads(state_path.read_text(encoding="utf-8"))
        credential = os.environ.get("ADS_API_KEY", "")
        if (not isinstance(state, dict)
                or not isinstance(state.get("apiKey"), str)
                or not credential.strip()
                or not secrets.compare_digest(state["apiKey"], credential)):
            raise ProcessError("runtime_credential_mismatch")
    except (OSError, ValueError, TypeError) as exc:
        raise ProcessError("runtime_ownership_unverified") from exc
    return current["port"]


def _extract_catalog_from_cli(output):
    """Parse official CLI's data-only JSON result, never its diagnostic lines."""
    if len(output) > 2 * 1024 * 1024:
        raise ProcessError("invalid_response")
    decoder = json.JSONDecoder()
    catalog = None
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(output[index:])
        except ValueError:
            continue
        if isinstance(value, dict) and isinstance(value.get("list"), list):
            catalog = value
    if catalog is None:
        raise ProcessError("invalid_response")
    return catalog


def profiles_via_managed_cli(page=1):
    """List metadata through the vendor's supported CLI, never a raw unguarded API.

    Only a verified, same-user runtime in the dedicated 0700 HOME can be used.
    The returned metadata is sanitized; the raw CLI output is discarded.
    """
    if type(page) is not int or not 1 <= page <= 1000:
        raise ProcessError("invalid_page")
    with _lifecycle_lock:
        from adspower_sessions import coordinate_cli_lifecycle
        with coordinate_cli_lifecycle():
            _verified_managed_cli()
            output = _cli(
                "get-browser-list", timeout=30,
                args=(json.dumps({"page": page, "limit": 50}, separators=(",", ":")),),
            )
    data = _extract_catalog_from_cli(output)
    profiles = []
    for item in data["list"]:
        if not isinstance(item, dict):
            continue
        profile_id = item.get("profile_id")
        if not isinstance(profile_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", profile_id):
            continue
        profiles.append({
            "profile_id": profile_id,
            "name": str(item.get("name") or "")[:100],
            "group_name": str(item.get("group_name") or "")[:80],
        })
    return {
        "profiles": profiles, "page": page, "count": len(profiles),
        "total": data.get("total") if type(data.get("total")) is int else None,
        "access_model": "managed_cli_local_process",
        "authenticated": None,
    }



def install_chrome_kernel_confirmed(version):
    """Manually install a selected official Chrome kernel in the managed runtime.

    Download reaching 100% is not enough: require an explicit completed state.
    No profile is opened or modified by this operation.
    """
    if type(version) is not str or not re.fullmatch(r"[0-9]{2,3}", version):
        raise ProcessError("invalid_kernel_version")
    with _lifecycle_lock:
        from adspower_sessions import coordinate_cli_lifecycle
        with coordinate_cli_lifecycle():
            _verified_managed_cli()
            output = _cli("download-kernel", timeout=900, args=(json.dumps({
                "kernel_type": "Chrome", "kernel_version": version
            }, separators=(",", ":")),))
    latest = _last_cli_object_with(output, "status")
    if latest.get("status") != "completed":
        raise ProcessError("kernel_installation_unverified")
    return {"installed": True, "kernel_type": "Chrome", "kernel_version": version}


def _last_cli_object_with(output, field):
    """Parse a data-only object from vendor stdout; never expose raw output."""
    if len(output) > 2 * 1024 * 1024:
        raise ProcessError("invalid_response")
    decoder = json.JSONDecoder()
    found = None
    for index, char in enumerate(output):
        if char != "{":
            continue
        try:
            data, _ = decoder.raw_decode(output[index:])
        except ValueError:
            continue
        if isinstance(data, dict) and field in data:
            found = data
    if found is None:
        raise ProcessError("invalid_response")
    return found


def _cli_browser_ws(output):
    data = _last_cli_object_with(output, "ws")
    ws = data.get("ws")
    address = ws.get("puppeteer") if isinstance(ws, dict) else None
    matched = re.fullmatch(
        r"ws://127\.0\.0\.1:(\d{2,5})/devtools/browser/[A-Za-z0-9-]+",
        address if isinstance(address, str) else "",
    )
    if matched is None or not 1024 <= int(matched.group(1)) <= 65535:
        raise ProcessError("invalid_debug_address")
    return address


@contextmanager
def _scoped_managed_browser(profile_id, config, permission):
    """Open one claimed profile, then release the state lock while it is in use."""
    from adspower_runtime import PROFILE_ID, selected_profile_ids
    from adspower_sessions import (
        _active, _closed, _read, _reconcile, _session_guard, _write,
    )

    if not config.get("adspower_enabled") or not config.get(permission):
        raise ProcessError("browser_test_disabled")
    if type(profile_id) is not str or not PROFILE_ID.fullmatch(profile_id):
        raise ProcessError("invalid_profile_id")
    if profile_id not in selected_profile_ids(config):
        raise ProcessError("profile_not_selected")

    browser = None
    with _session_guard() as (path, pid):
        state = _reconcile(path, _read(path, pid))
        if profile_id in state["profiles"]:
            raise ProcessError("profile_already_managed")
        if len(state["profiles"]) >= config.get("adspower_active_limit", 1):
            raise ProcessError("managed_profile_capacity_reached")
        if _active(profile_id) != "Inactive":
            raise ProcessError("profile_already_open")

        # Record ownership BEFORE starting a command that could time out after
        # successfully opening a real browser.
        state["profiles"].append(profile_id)
        _write(path, state)
        try:
            output = _cli("open-browser", args=(json.dumps({
                "profile_id": profile_id, "headless": "1", "ip_tab": "0",
                "proxy_detection": "0", "last_opened_tabs": "0",
                "password_filling": "0", "password_saving": "0",
            }, separators=(",", ":")),), timeout=120)
            address = _cli_browser_ws(output)
            try:
                from DrissionPage import Chromium
                browser = Chromium(address)
            except Exception as exc:
                raise ProcessError("browser_page_unverified") from exc
        except Exception:
            try:
                _closed(profile_id)
            except Exception as exc:
                # Never erase a claim while a browser might still run.
                raise ProcessError("browser_cleanup_failed") from exc
            state["profiles"].remove(profile_id)
            _write(path, state)
            raise

    try:
        yield browser
    finally:
        try:
            with _session_guard() as (path, pid):
                state = _read(path, pid)
                if profile_id not in state["profiles"]:
                    raise ProcessError("managed_session_state_unverified")
                _closed(profile_id)
                state["profiles"].remove(profile_id)
                _write(path, state)
        except Exception as exc:
            raise ProcessError("browser_cleanup_failed") from exc


@contextmanager
def temporary_managed_browser(profile_id, config):
    """Lease a selected profile for the manual owned-page acceptance test."""
    from adspower_runtime import scheduler, selected_profile_ids

    with scheduler.reserve(profile_id, selected_profile_ids(config)):
        with _scoped_managed_browser(profile_id, config, "adspower_managed_cli_owned_page") as browser:
            yield browser


@contextmanager
def registration_managed_browser(profile_id, config):
    """Lease a selected profile for the registration caller's account attempt."""
    with _scoped_managed_browser(
        profile_id, config, "adspower_managed_cli_registration"
    ) as browser:
        yield browser


def smoke_owned_page_via_managed_cli(profile_id, config):
    """Validate the shared browser/page contract on a self-authored data URL."""
    from owned_browser_session import managed_browser_session

    with managed_browser_session(profile_id, config) as session:
        try:
            session.page.get("data:text/html,<title>AdsPower%20Smoke</title>"
                             "<h1>Authorized%20Test</h1>")
            if "Authorized Test" not in session.page.html:
                raise ProcessError("browser_page_unverified")
        except ProcessError:
            raise
        except Exception as exc:
            raise ProcessError("browser_page_unverified") from exc
    return {
        "ok": True, "profile_id": profile_id,
        "page": "self_authored_data_url",
        "access_model": "managed_cli_local_process",
        "authenticated": None,
    }
