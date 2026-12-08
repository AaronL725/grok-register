"""Explicitly confirmed, isolated CLI package installation.

This module never starts the browser runtime or operates profiles.
"""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import threading
from uuid import uuid4


PACKAGE = "adspower-browser"
REGISTRY = "https://registry.npmjs.org/"
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
_INSTALL_LOCK = threading.Lock()


class InstallError(RuntimeError):
    pass


def install_root():
    return Path.home() / ".local" / "share" / "grok-register" / "adspower-cli"


def managed_binary():
    return install_root() / "active" / "bin" / PACKAGE


def installed_version():
    manifest = install_root() / "active" / "lib" / "node_modules" / PACKAGE / "package.json"
    if not managed_binary().is_file() or not manifest.is_file():
        return None
    try:
        version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    except (ValueError, KeyError, OSError):
        return None
    return version if isinstance(version, str) and _VERSION.fullmatch(version) else None


def _prerequisites():
    if sys.platform != "linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise InstallError("安装入口仅支持 Linux AMD64")
    if not shutil.which("node") or not shutil.which("npm"):
        raise InstallError("缺少 Node.js 和 npm，请在独立 Linux AMD64 运行环境中安装 Node.js 22")


def _npm(args, timeout):
    # Never forward the AdsPower key, app credentials, or npm auth tokens to the subprocess.
    # Pass the minimum environment required for public npm downloads.
    allowed = {"PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TZ",
               "SSL_CERT_FILE", "SSL_CERT_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
               "http_proxy", "https_proxy", "no_proxy",
               "NODE_EXTRA_CA_CERTS", "NODE_USE_ENV_PROXY"}
    env = {key: value for key, value in os.environ.items() if key in allowed}
    try:
        result = subprocess.run(
            ["npm", *args], capture_output=True, text=True, timeout=timeout,
            check=False, env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise InstallError("npm_timeout") from exc
    except OSError as exc:
        raise InstallError("npm_launch_failed") from exc
    if result.returncode:
        # Return a fixed diagnostic category only; npm output can include
        # credentials, proxy URLs, and private paths.
        output = (result.stderr or "") + "\n" + (result.stdout or "")
        if any(code in output for code in (
                "SELF_SIGNED_CERT_IN_CHAIN", "UNABLE_TO_VERIFY_LEAF_SIGNATURE",
                "UNABLE_TO_GET_ISSUER_CERT", "CERT_HAS_EXPIRED")):
            raise InstallError("npm_tls_certificate_error")
        if any(code in output for code in (
                "EAI_AGAIN", "ENOTFOUND", "ECONNREFUSED", "ETIMEDOUT",
                "ECONNRESET", "ENETUNREACH", "EHOSTUNREACH")):
            raise InstallError("npm_network_error")
        raise InstallError("npm_execution_failed")
    return result.stdout.strip()


def preview_latest():
    _prerequisites()
    data = _npm(["view", f"{PACKAGE}@latest", "version", "--json", f"--registry={REGISTRY}"], 45)
    try:
        version = json.loads(data)
    except ValueError as exc:
        raise InstallError("无法解析 npm 最新稳定版本") from exc
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise InstallError("npm 最新版本格式异常")
    return {"version": version, "installed_version": installed_version()}


def install_confirmed(version):
    if not _INSTALL_LOCK.acquire(blocking=False):
        raise InstallError("另一项 CLI 安装正在进行")
    try:
        latest = preview_latest()["version"]
        if type(version) is not str or version != latest:
            raise InstallError("最新版本已变化，请重新查看版本并确认")
        root = install_root()
        prefix = root / "versions" / version
        binary = prefix / "bin" / PACKAGE
        manifest = prefix / "lib" / "node_modules" / PACKAGE / "package.json"
        if not binary.is_file() or not manifest.is_file():
            prefix.mkdir(parents=True, exist_ok=True)
            _npm([
                "install", "--global", "--prefix", str(prefix),
                "--ignore-scripts", "--no-audit", "--no-fund", "--no-progress",
                "--no-update-notifier", f"--registry={REGISTRY}",
                f"{PACKAGE}@{version}",
            ], 180)
        try:
            installed = json.loads(manifest.read_text(encoding="utf-8"))
            if installed.get("name") != PACKAGE or installed.get("version") != version:
                raise InstallError("安装后的软件包版本校验失败")
            if not binary.is_file():
                raise InstallError("安装后的 CLI 入口文件不存在")
        except (OSError, ValueError) as exc:
            raise InstallError("无法验证安装的软件包") from exc

        root.mkdir(parents=True, exist_ok=True)
        candidate = root / (".active-" + uuid4().hex)
        candidate.symlink_to(prefix, target_is_directory=True)
        try:
            os.replace(candidate, root / "active")
        finally:
            candidate.unlink(missing_ok=True)
        return {"version": version, "installed": True}
    finally:
        _INSTALL_LOCK.release()
