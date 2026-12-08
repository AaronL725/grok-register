"""Explicit CLI lifecycle controls in a dedicated private runtime home.

Only the official CLI can manage the vendor child process. This module does
not operate browser profiles, install kernels, or integrate registration.
"""
import hashlib
import json
import os
from pathlib import Path
import re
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


def _cli(command, timeout=15):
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
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home)
    env["XDG_DATA_HOME"] = str(home)
    try:
        result = subprocess.run(
            [str(binary), command], cwd=home, env=env,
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
