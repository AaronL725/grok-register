"""Offline prerequisites for an independently administered AdsPower CLI.

No CLI commands, runtime requests, profile operations or registration hooks.
"""
from datetime import datetime, timezone
import os
import shutil


def inspect_local_prerequisites():
    from adspower_installer import installed_version, managed_binary

    version = installed_version()
    cli_present = bool(shutil.which("adspower-browser")) or (version is not None and managed_binary().is_file())
    credentials_present = bool(os.environ.get("ADS_API_KEY", "").strip())
    if not cli_present:
        status = "missing_dependency"
    elif not credentials_present:
        status = "missing_credentials"
    else:
        status = "unverified"
    return {
        "status": status,
        "cli_present": cli_present,
        "managed_version": version,
        "credentials_present": credentials_present,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
