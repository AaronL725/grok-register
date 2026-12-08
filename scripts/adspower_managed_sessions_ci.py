"""Explicit one-profile live acceptance of the project's managed CLI sessions.

This is only executed by the manually authorized GitHub Actions workflow.
It uses the already installed official npm CLI and the runner's private HOME,
then tests the actual project's durable lifecycle and local ownership checks.
Never print account contents, API key, profile ID, vendor logs or CDP addresses.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess

import adspower_runtime_process as runtime
from adspower_sessions import (
    _active, list_managed_sessions, start_managed_profile, stop_managed_profile,
)

_PROFILE = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


class LiveSessionError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(status)


def _configure_official_cli():
    """Map the runner's official global install to the project's path checks.

    The production app normally uses its own per-user managed installation;
    CI already installed the exact official npm package globally, so only
    those three path-locator functions need adapting for this acceptance.
    The actual owner attestation, CLI launch and session code remain intact.
    """
    binary = shutil.which("ads")
    if not binary:
        raise LiveSessionError("official_cli_unavailable")
    try:
        npm = subprocess.run(["npm", "root", "-g"], check=True,
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        raise LiveSessionError("official_cli_installation_unverified") from None
    package = Path(npm.stdout.strip()) / "adspower-browser"
    expected = package / "cwd" / "lib" / "main.min.js"
    if not expected.is_file():
        raise LiveSessionError("official_cli_installation_unverified")
    home = Path(os.environ.get("HOME", ""))
    if not home.is_dir() or home.is_symlink() or home.stat().st_mode & 0o077:
        raise LiveSessionError("private_runtime_home_unverified")
    runtime.managed_binary = lambda: Path(binary)
    runtime.install_root = lambda: package
    runtime.runtime_home = lambda: home


def run_once():
    profile = os.environ.get("ADS_ACCEPTANCE_PROFILE_ID", "")
    if not _PROFILE.fullmatch(profile):
        raise LiveSessionError("selected_profile_not_configured")
    if not os.environ.get("ADS_API_KEY", "").strip():
        raise LiveSessionError("missing_credentials")
    _configure_official_cli()
    cfg = {
        "adspower_enabled": True,
        "adspower_managed_cli_sessions": True,
        "adspower_profile_ids": profile,
        "adspower_active_limit": 1,
    }
    print("Project managed sessions: checking initial profile state")
    initial = list_managed_sessions(cfg)
    if initial["profiles"] or initial["count"] != 0:
        raise LiveSessionError("unexpected_managed_profiles")
    if _active(profile) != "Inactive":
        raise LiveSessionError("selected_profile_already_open")

    failure = None
    try:
        print("Project managed sessions: opening selected existing profile")
        opened = start_managed_profile(profile, cfg)
        if opened.get("status") != "running":
            raise LiveSessionError("project_open_unverified")
        state = list_managed_sessions(cfg)
        if (state["profiles"] != [profile] or state["count"] != 1
                or state["access_model"] != "managed_cli_local_process"
                or _active(profile) != "Active"):
            raise LiveSessionError("project_active_state_unverified")
    except Exception as exc:
        failure = exc
    finally:
        # Only a session recorded as owned by the project can be closed here.
        # Never send close-browser for a profile opened by another actor.
        try:
            recorded = list_managed_sessions(cfg)
            if profile in recorded["profiles"]:
                print("Project managed sessions: closing project-owned profile")
                stop_managed_profile(profile, cfg)
        except Exception as exc:
            raise LiveSessionError("project_cleanup_unverified") from exc
    if failure:
        raise LiveSessionError("project_open_or_tracking_failed") from failure
    print("Project managed sessions: verifying final inactive state")
    final = list_managed_sessions(cfg)
    if final["count"] or final["profiles"] or _active(profile) != "Inactive":
        raise LiveSessionError("project_close_unverified")


def main():
    if os.environ.get("ADS_ACCEPTANCE_RUN_PROJECT_SESSIONS") != "true":
        print("Project managed sessions: NOT RUN (explicit opt-in required)")
        return 0
    try:
        run_once()
    except Exception as exc:
        # Only emit the strict internal status/class name; vendor output may
        # contain credentials, profile metadata, cookies or CDP information.
        safe = getattr(exc, "status", None)
        if not isinstance(safe, str) or not re.fullmatch(r"[a-z][a-z0-9_]{1,90}", safe):
            safe = "session_acceptance_failed"
        print("Project managed sessions: FAILED (" + safe + ")")
        return 1
    print("Project managed sessions: PASS (one profile, durable start/status/close)")
    print("This does not demonstrate vendor HTTP per-request API Key enforcement.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
