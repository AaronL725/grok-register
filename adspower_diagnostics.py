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
    messages = {
        "missing_dependency": "未找到 AdsPower CLI；尚未连接运行时",
        "missing_credentials": "尚未提供 ADS_API_KEY；未验证运行时和账号权限",
        "unverified": "仅已确认本地 CLI 和 Key 存在；尚未测试登录态、运行时连接或会员权限",
    }
    return {
        "status": status,
        "message": messages[status],
        "cli_present": cli_present,
        "managed_version": version,
        "credentials_present": credentials_present,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
