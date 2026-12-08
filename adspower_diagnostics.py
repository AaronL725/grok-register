"""Offline prerequisites for an independently administered AdsPower CLI.

No CLI commands, runtime requests, profile operations or registration hooks.
"""
from datetime import datetime, timezone
import os
import shutil


def inspect_local_prerequisites():
    cli_present = shutil.which("adspower-browser") is not None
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
        "credentials_present": credentials_present,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
