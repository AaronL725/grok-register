"""Explicit, real AdsPower managed-runtime acceptance inside a trusted Linux container.

Never executes third-party registrations or exposes credentials/profile metadata.
Opted-in GitHub Actions runs this as the same non-root WebUI OS account.
"""
import os
from pathlib import Path
import re
import shutil

from adspower_installer import install_confirmed
from adspower_runtime import PROFILE_ID
from adspower_runtime_process import (
    ProcessError, install_chrome_kernel_confirmed,
    smoke_owned_page_via_managed_cli, start_confirmed, stop_confirmed,
)
from adspower_sessions import (
    SessionError, list_managed_sessions, start_managed_profile,
    stop_managed_profile,
)

_VERSION = re.compile(r"[0-9]{2,3}\Z")
_PINNED_CLI_VERSION = "2.1.7"


class ContainerAcceptanceError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__(status)


def run_once():
    profile = os.environ.get("ADS_ACCEPTANCE_PROFILE_ID", "")
    version = os.environ.get("ADS_ACCEPTANCE_KERNEL_VERSION", "")
    if not PROFILE_ID.fullmatch(profile):
        raise ContainerAcceptanceError("selected_profile_not_configured")
    if not _VERSION.fullmatch(version):
        raise ContainerAcceptanceError("kernel_version_required")
    if not os.environ.get("ADS_API_KEY", "").strip():
        raise ContainerAcceptanceError("missing_credentials")
    if os.getuid() == 0 or not shutil.which("node") or not shutil.which("npm"):
        raise ContainerAcceptanceError("same_user_node_prerequisites_missing")
    home = Path.home()
    if home.is_symlink() or not home.is_dir() or home.stat().st_uid != os.getuid():
        raise ContainerAcceptanceError("same_user_home_unverified")

    config = {
        "adspower_enabled": True,
        "adspower_managed_cli_readonly": True,
        "adspower_managed_cli_owned_page": True,
        "adspower_managed_cli_sessions": True,
        "adspower_profile_ids": profile,
        "adspower_active_limit": 1,
    }

    # No vendor binaries or kernels were shipped in the optional Docker image.
    print("Container stage: install pinned official CLI")
    result = install_confirmed(_PINNED_CLI_VERSION)
    if result.get("version") != _PINNED_CLI_VERSION or not result.get("installed"):
        raise ContainerAcceptanceError("official_cli_installation_unverified")

    started = False
    try:
        print("Container stage: start locally owned runtime")
        state = start_confirmed()
        if state.get("status") != "running":
            raise ContainerAcceptanceError("container_runtime_start_unverified")
        started = True
        print("Container stage: download and verify official Chrome kernel")
        kernel = install_chrome_kernel_confirmed(version)
        if not kernel.get("installed"):
            raise ContainerAcceptanceError("container_kernel_installation_unverified")

        print("Container stage: real CDP owned-page verification")
        smoke = smoke_owned_page_via_managed_cli(profile, config)
        if (smoke.get("ok") is not True
                or smoke.get("access_model") != "managed_cli_local_process"):
            raise ContainerAcceptanceError("container_cdp_smoke_unverified")

        # The browser dependency is available inside the built image; keep the
        # credential-free import preflight independent of that dependency.
        from owned_signup_e2e import SandboxFlowError, run_owned_signup

        print("Container stage: real loopback signup sandbox verification")
        try:
            signup = run_owned_signup("adspower", profile_id=profile, config=config)
        except SandboxFlowError as exc:
            stages = {"sandbox_start", "browser_open", "signup_navigation", "signup_form",
                      "signup_submit", "verification_form", "verification_submit",
                      "completion_check", "browser_close", "sandbox_close"}
            print("Owned sandbox failure stage: " +
                  (exc.stage if exc.stage in stages else "unknown"))
            counts = getattr(exc, "post_counts", None)
            if counts is not None:
                print(f"Owned sandbox HTTP POST counts: signup={counts[0]}, verify={counts[1]}")
            raise
        if signup != {"ok": True, "backend": "adspower",
                      "target": "loopback_signup_sandbox", "simulated": True}:
            raise ContainerAcceptanceError("container_signup_sandbox_unverified")

        # Exercise the durable manual profile manager independently of the
        # short-lived page smoke: one explicit open, list, and confirmed close.
        claimed = False
        try:
            print("Container stage: verify project-managed profile lifecycle")
            opened = start_managed_profile(profile, config)
            claimed = opened.get("status") == "running"
            if not claimed:
                raise ContainerAcceptanceError("container_profile_open_unverified")
            listing = list_managed_sessions(config)
            if listing.get("count") != 1 or listing.get("profiles") != [profile]:
                raise ContainerAcceptanceError("container_profile_tracking_unverified")
        finally:
            if profile in list_managed_sessions(config)["profiles"]:
                stop_managed_profile(profile, config)
        final = list_managed_sessions(config)
        if final.get("profiles") or final.get("count") != 0:
            raise ContainerAcceptanceError("container_profile_close_unverified")
    finally:
        if started:
            try:
                print("Container stage: clean up vendor runtime")
                stop_confirmed()
            except (ProcessError, SessionError) as exc:
                raise ContainerAcceptanceError("container_runtime_cleanup_unverified") from exc


def _report_exception_chain(error):
    """Report exception types and fixed source locations, never exception text."""
    from traceback import walk_tb

    source_files = {
        "adspower_container_live.py", "owned_signup_e2e.py",
        "owned_signup_sandbox.py", "owned_browser_session.py",
    }
    seen = set()
    while error is not None and id(error) not in seen and len(seen) < 8:
        seen.add(id(error))
        kind = type(error).__name__
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,100}", kind):
            kind = "UnknownException"
        locations = []
        for frame, line in walk_tb(error.__traceback__):
            filename = Path(frame.f_code.co_filename).name
            if filename in source_files:
                locations.append(f"{filename}:{line}")
            elif frame.f_globals.get("__name__") in {
                "DrissionPage._units.clicker", "DrissionPage._pages.chromium_base",
                "DrissionPage._functions.tools", "DrissionPage._base.driver",
            }:
                locations.append(f"DrissionPage/{filename}:{line}")
        print("Acceptance exception: " + kind +
              (" at " + " -> ".join(locations) if locations else ""))
        error = error.__cause__ or error.__context__


def main():
    if os.environ.get("ADS_ACCEPTANCE_RUN_CONTAINER") != "true":
        print("Container live acceptance: NOT RUN (explicit opt-in required)")
        return 0
    try:
        run_once()
    except Exception as exc:
        _report_exception_chain(exc)
        safe = getattr(exc, "status", None)
        if not isinstance(safe, str) or not re.fullmatch(r"[a-z][a-z0-9_]{1,100}", safe):
            safe = "container_acceptance_failed"
        print("Container live acceptance: FAILED (" + safe + ")")
        return 1
    print("Container live acceptance: PASS (official CLI, kernel, CDP, owned signup sandbox, managed sessions)")
    print("Raw vendor HTTP per-request authentication remains a separate check.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
