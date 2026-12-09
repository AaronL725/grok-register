#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""GUI 与 CLI 主入口，并为拆分后的注册模块保留兼容适配。"""

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext
    TK_AVAILABLE = True
    TK_IMPORT_ERROR = None
except ImportError as exc:
    tk = None
    ttk = None
    messagebox = None
    scrolledtext = None
    TK_AVAILABLE = False
    TK_IMPORT_ERROR = exc
import threading
import datetime
import time
import os
import sys
import gc
import queue
import secrets
import struct
import random
import re
import string
import json
import base64
import select
import socket
import socketserver
import ssl
import urllib.parse
import tempfile
import traceback

os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")

from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.errors import PageDisconnectedError
from curl_cffi import requests

import functools
import types
import app_config as _app_config
import account_outputs as _account_outputs
import browser_runtime as _browser_runtime
import mail_service as _mail_service
import registration_browser as _registration_browser
import sso_risk as _sso_risk
from app_config import (
    DEFAULT_CONFIG, ConfigError, config, load_config, save_config,
    validate_config, validate_config_structure, validate_run_requirements,
)



MEMORY_CLEANUP_INTERVAL = 5

UI_BG = "#242424"
UI_PANEL_BG = "#2b2b2b"
UI_FG = "#f2f2f2"
UI_MUTED_FG = "#b8b8b8"
UI_ENTRY_BG = "#333333"
UI_BUTTON_BG = "#3a3a3a"
UI_ACTIVE_BG = "#4a6078"




class RegistrationCancelled(Exception):
    pass


class AccountRetryNeeded(Exception):
    pass




class RemoteTokenCompatibilityError(RuntimeError):
    pass


class RemoteTokenRequestError(RuntimeError):
    pass


def log_exception(context, exc, log_callback=None):
    message = f"{context}: {exc.__class__.__name__}: {exc}"
    if log_callback:
        log_callback(f"[!] {message}")
    else:
        print(f"[!] {message}", file=sys.stderr)
    return message














def ensure_stable_python_runtime():
    if sys.version_info < (3, 14) or os.environ.get("DPE_REEXEC_DONE") == "1":
        return

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(local_app_data, "Programs", "Python", "Python312", "python.exe"),
        os.path.join(local_app_data, "Programs", "Python", "Python313", "python.exe"),
    ]

    current_python = os.path.normcase(os.path.abspath(sys.executable))
    for candidate in candidates:
        if not os.path.isfile(candidate):
            continue
        if os.path.normcase(os.path.abspath(candidate)) == current_python:
            return

        print(
            f"[*] 检测到 Python {sys.version.split()[0]}，自动切换到更稳定的解释器: {candidate}"
        )
        env = os.environ.copy()
        env["DPE_REEXEC_DONE"] = "1"
        os.execve(candidate, [candidate, os.path.abspath(__file__), *sys.argv[1:]], env)


def warn_runtime_compatibility():
    if sys.version_info >= (3, 14):
        print(
            "[提示] 当前 Python 为 3.14+；若出现 Mail.tm TLS 异常，建议改用 Python 3.12 或 3.13。"
        )


ensure_stable_python_runtime()
warn_runtime_compatibility()































































































def _make_compat_proxy(module, name, binder=None):
    target = getattr(module, name)
    @functools.wraps(target)
    def proxy(*args, **kwargs):
        if binder is not None:
            binder()
        return getattr(module, name)(*args, **kwargs)
    return proxy


def _bind_browser_runtime():
    _browser_runtime.configure_runtime(config)


def _bind_account_outputs():
    _account_outputs.configure_token_runtime(
        config, http_get, http_post, log_exception,
        compatibility_error=RemoteTokenCompatibilityError,
        request_error=RemoteTokenRequestError,
    )


def _bind_sso_risk():
    _sso_risk.configure_risk_runtime(config, http_get)


def _bind_mail_service():
    _mail_service.bind_runtime(globals())
    _current = globals().get("generate_username")
    _standard = _MAIL_COMPAT_PROXIES.get("generate_username")
    if _current is not None and _current is not _standard:
        _mail_service.generate_username = _current
    elif _standard is not None:
        _mail_service.generate_username = _MAIL_ORIGINALS["generate_username"]


def _bind_registration_browser():
    _registration_browser.bind_runtime(globals())


LocalAuthProxyBridge = _browser_runtime.LocalAuthProxyBridge
for _name in ['get_configured_proxy', 'get_proxies', '_parse_proxy_url', '_safe_proxy_port', '_proxy_has_auth', '_strip_proxy_auth', '_proxy_endpoint_terms', 'is_proxy_connection_error', 'page_has_proxy_error', '_ReusableThreadingTCPServer', '_proxy_recv_until_headers', '_proxy_relay', '_LocalAuthProxyBridgeHandler', 'LocalAuthProxyBridge', 'prepare_browser_proxy', 'apply_browser_proxy_option', 'create_browser_options', '_build_request_kwargs', 'http_get', 'http_post']:
    if _name.startswith("_") and _name in {"_ReusableThreadingTCPServer", "_LocalAuthProxyBridgeHandler", "_proxy_recv_until_headers", "_proxy_relay"}:
        continue
    if _name != "LocalAuthProxyBridge":
        globals()[_name] = _make_compat_proxy(_browser_runtime, _name, _bind_browser_runtime)
for _name in ['resolve_grok2api_local_token_file', '_normalize_sso_token', 'add_token_to_grok2api_local_pool', 'get_grok2api_remote_api_bases', 'add_token_to_grok2api_remote_pool', 'add_token_to_grok2api_pools']:
    globals()[_name] = _make_compat_proxy(_account_outputs, _name, _bind_account_outputs)
_MAIL_ORIGINALS = dict((name, getattr(_mail_service, name)) for name in ['_pick_list_payload', 'cloudflare_apply_auth_params', 'cloudflare_build_headers', 'cloudflare_create_account', 'cloudflare_create_temp_address', 'cloudflare_get_domains', 'cloudflare_get_message_detail', 'cloudflare_get_messages', 'cloudflare_get_oai_code', 'cloudflare_get_token', 'cloudflare_is_admin_create_path', 'cloudflare_next_default_domain', 'cloudmail_get_email_and_token', 'cloudmail_get_messages', 'cloudmail_get_oai_code', 'cloudmail_next_domain', 'create_account', 'duckmail_get_oai_code', 'extract_verification_code', 'generate_username', 'get_cloudflare_api_base', 'get_cloudflare_api_key', 'get_cloudflare_auth_mode', 'get_cloudflare_path', 'get_cloudmail_api_base', 'get_cloudmail_path', 'get_cloudmail_public_token', 'get_domains', 'get_duckmail_api_key', 'get_email_and_token', 'get_email_provider', 'release_email_lease', 'get_message_detail', 'get_messages', 'get_oai_code', 'get_token', 'get_user_agent', 'get_yyds_api_key', 'get_yyds_jwt', 'pick_domain', 'yyds_create_account', 'yyds_generate_username', 'yyds_get_domains', 'yyds_get_email_and_token', 'yyds_get_message_detail', 'yyds_get_messages', 'yyds_get_oai_code', 'yyds_get_token', 'yyds_pick_domain'])
_MAIL_COMPAT_PROXIES = dict()
for _name in ['_pick_list_payload', 'cloudflare_apply_auth_params', 'cloudflare_build_headers', 'cloudflare_create_account', 'cloudflare_create_temp_address', 'cloudflare_get_domains', 'cloudflare_get_message_detail', 'cloudflare_get_messages', 'cloudflare_get_oai_code', 'cloudflare_get_token', 'cloudflare_is_admin_create_path', 'cloudflare_next_default_domain', 'cloudmail_get_email_and_token', 'cloudmail_get_messages', 'cloudmail_get_oai_code', 'cloudmail_next_domain', 'create_account', 'duckmail_get_oai_code', 'extract_verification_code', 'generate_username', 'get_cloudflare_api_base', 'get_cloudflare_api_key', 'get_cloudflare_auth_mode', 'get_cloudflare_path', 'get_cloudmail_api_base', 'get_cloudmail_path', 'get_cloudmail_public_token', 'get_domains', 'get_duckmail_api_key', 'get_email_and_token', 'get_email_provider', 'release_email_lease', 'get_message_detail', 'get_messages', 'get_oai_code', 'get_token', 'get_user_agent', 'get_yyds_api_key', 'get_yyds_jwt', 'pick_domain', 'yyds_create_account', 'yyds_generate_username', 'yyds_get_domains', 'yyds_get_email_and_token', 'yyds_get_message_detail', 'yyds_get_messages', 'yyds_get_oai_code', 'yyds_get_token', 'yyds_pick_domain']:
    _proxy = _make_compat_proxy(_mail_service, _name, _bind_mail_service)
    _MAIL_COMPAT_PROXIES[_name] = _proxy
    globals()[_name] = _proxy
for _name in ['generate_random_birthdate', 'response_preview', 'is_cloudflare_block_response', 'set_birth_date', 'set_tos_accepted', 'encode_grpc_nsfw_settings', 'update_nsfw_settings', 'enable_nsfw_for_token', 'stop_browser_proxy_bridge', 'start_browser', 'stop_browser', 'restart_browser', 'cleanup_runtime_memory', 'refresh_active_page', 'click_email_signup_button', 'open_signup_page', 'has_profile_form', 'fill_email_and_submit', 'fill_code_and_submit', 'getTurnstileToken', 'build_profile', 'fill_profile_and_submit', 'wait_for_sso_cookie']:
    globals()[_name] = _make_compat_proxy(_registration_browser, _name, _bind_registration_browser)


def __getattr__(name):
    if name == "CONFIG_FILE":
        return _app_config.CONFIG_FILE
    if name == "SIGNUP_URL":
        return _registration_browser.SIGNUP_URL
    if name in {"browser", "page", "browser_proxy_bridge", "browser_started_with_proxy", "cf_clearance"}:
        return getattr(_registration_browser, name)
    if name in {"_cf_domain_index", "_cloudmail_domain_index"}:
        return getattr(_mail_service, name)
    raise AttributeError(name)


class _CompatibilityModule(types.ModuleType):
    def __setattr__(self, name, value):
        if name == "CONFIG_FILE":
            _app_config.CONFIG_FILE = str(value)
            self.__dict__.pop(name, None)
            return
        if name == "SIGNUP_URL":
            _registration_browser.SIGNUP_URL = str(value)
            self.__dict__.pop(name, None)
            return
        if name == "config":
            if value is not _app_config.config:
                if not isinstance(value, dict):
                    raise TypeError("config must be a dict")
                _app_config.config.clear()
                _app_config.config.update(value)
            value = _app_config.config
        elif name in {"_cf_domain_index", "_cloudmail_domain_index"}:
            setattr(_mail_service, name, int(value))
            self.__dict__.pop(name, None)
            return
        elif name in {"browser", "page", "browser_proxy_bridge", "browser_started_with_proxy", "cf_clearance"}:
            setattr(_registration_browser, name, value)
            self.__dict__.pop(name, None)
            return
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _CompatibilityModule


def raise_if_cancelled(cancel_callback=None):
    if cancel_callback and cancel_callback():
        raise RegistrationCancelled("用户停止注册")


def sleep_with_cancel(seconds, cancel_callback=None):
    deadline = time.time() + max(seconds, 0)
    while True:
        raise_if_cancelled(cancel_callback)
        remaining = deadline - time.time()
        if remaining <= 0:
            return
        time.sleep(min(0.2, remaining))




















































































def calculate_gui_window_size(screen_width, screen_height):
    """Return a screen-aware initial and minimum GUI size."""
    try:
        screen_width = int(screen_width)
    except (TypeError, ValueError):
        screen_width = 1120
    try:
        screen_height = int(screen_height)
    except (TypeError, ValueError):
        screen_height = 900

    screen_width = max(640, screen_width)
    screen_height = max(480, screen_height)
    width = min(1120, max(720, int(screen_width * 0.92)))
    height = min(900, max(520, int(screen_height * 0.86)))
    width = min(width, screen_width)
    height = min(height, screen_height)
    min_width = min(width, 900)
    min_height = min(height, 600)
    return width, height, min_width, min_height


class ScrollableFrame(tk.Frame if TK_AVAILABLE else object):
    """A vertically scrollable frame that leaves sibling controls fixed."""

    def __init__(self, parent, bg=UI_BG, canvas_height=440, **kwargs):
        if not TK_AVAILABLE:
            raise RuntimeError("Tkinter is required for the scrollable GUI")
        super().__init__(parent, bg=bg, **kwargs)
        self._bg = bg
        self.canvas = tk.Canvas(
            self,
            bg=bg,
            highlightthickness=0,
            borderwidth=0,
            height=canvas_height,
        )
        self.scrollbar = tk.Scrollbar(
            self,
            orient=tk.VERTICAL,
            command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.content = tk.Frame(self.canvas, bg=bg, padx=10, pady=10)
        self._window_id = self.canvas.create_window(
            (0, 0),
            window=self.content,
            anchor="nw",
        )

        self.canvas.grid(row=0, column=0, sticky=tk.NSEW)
        self.scrollbar.grid(row=0, column=1, sticky=tk.NS)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.content.bind("<Configure>", self._on_content_configure, add="+")
        self.canvas.bind("<Configure>", self._on_canvas_configure, add="+")
        self.bind("<Destroy>", self._on_destroy, add="+")

        self._wheel_bindings = {}
        self._wheel_toplevel = self.winfo_toplevel()
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            func_id = self._wheel_toplevel.bind(sequence, self._on_mousewheel, add="+")
            if func_id:
                self._wheel_bindings[sequence] = func_id

    def _on_content_configure(self, _event=None):
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.configure(scrollregion=bbox)

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._window_id, width=max(1, event.width))

    def _pointer_is_inside(self):
        try:
            widget = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except (tk.TclError, AttributeError):
            return False
        while widget is not None:
            if widget is self:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _on_mousewheel(self, event):
        if not self._pointer_is_inside():
            return None
        delta = int(getattr(event, "delta", 0) or 0)
        number = getattr(event, "num", None)
        if number == 4:
            units = -1
        elif number == 5:
            units = 1
        elif delta:
            if abs(delta) >= 120:
                units = -int(delta / 120)
            else:
                units = -1 if delta > 0 else 1
        else:
            return None
        self.canvas.yview_scroll(units, "units")
        return "break"

    def _on_destroy(self, event):
        if event.widget is not self:
            return
        try:
            for sequence, func_id in self._wheel_bindings.items():
                self._wheel_toplevel.unbind(sequence, func_id)
        except (tk.TclError, AttributeError):
            pass
        self._wheel_bindings.clear()


def setup_light_theme(root):
    try:
        root.option_add("*Background", UI_BG)
        root.option_add("*Foreground", UI_FG)
        root.option_add("*selectBackground", UI_ACTIVE_BG)
        root.option_add("*selectForeground", UI_FG)
        root.option_add("*insertBackground", UI_FG)
        root.option_add("*Entry.Background", UI_ENTRY_BG)
        root.option_add("*Text.Background", UI_ENTRY_BG)
        root.option_add("*Menu.Background", UI_ENTRY_BG)
        root.option_add("*Menu.Foreground", UI_FG)
        style = ttk.Style(root)
        available = set(style.theme_names())
        if "clam" in available:
            style.theme_use("clam")
        elif "default" in available:
            style.theme_use("default")
        root.configure(bg=UI_BG)
        style.configure(".", background=UI_BG, foreground=UI_FG, fieldbackground=UI_ENTRY_BG)
        style.configure("TFrame", background=UI_BG)
        style.configure("TLabelframe", background=UI_BG, foreground=UI_FG)
        style.configure("TLabelframe.Label", background=UI_BG, foreground=UI_FG)
        style.configure("TLabel", background=UI_BG, foreground=UI_FG)
        style.configure("TCheckbutton", background=UI_BG, foreground=UI_FG)
        style.configure("TButton", background=UI_BUTTON_BG, foreground=UI_FG)
        style.configure("TEntry", fieldbackground=UI_ENTRY_BG, foreground=UI_FG)
        style.configure("TCombobox", fieldbackground=UI_ENTRY_BG, foreground=UI_FG)
        style.configure("TSpinbox", fieldbackground=UI_ENTRY_BG, foreground=UI_FG)
    except Exception:
        pass


def tk_label(parent, text="", **kwargs):
    return tk.Label(parent, text=text, bg=kwargs.pop("bg", UI_BG), fg=kwargs.pop("fg", UI_FG), **kwargs)


def tk_entry(parent, textvariable=None, width=30, **kwargs):
    return tk.Entry(
        parent,
        textvariable=textvariable,
        width=width,
        bg=UI_ENTRY_BG,
        fg=UI_FG,
        insertbackground=UI_FG,
        disabledbackground="#2f2f2f",
        disabledforeground=UI_MUTED_FG,
        highlightthickness=1,
        highlightbackground="#555555",
        relief=tk.SOLID,
        **kwargs,
    )


def tk_button(parent, text="", command=None, state="normal", **kwargs):
    return tk.Button(
        parent,
        text=text,
        command=command,
        state=state,
        bg=UI_BUTTON_BG,
        fg=UI_FG,
        activebackground=UI_ACTIVE_BG,
        activeforeground=UI_FG,
        disabledforeground="#777777",
        relief=tk.RAISED,
        padx=10,
        pady=3,
        **kwargs,
    )


def tk_checkbutton(parent, text="", variable=None, **kwargs):
    return tk.Checkbutton(
        parent,
        text=text,
        variable=variable,
        bg=UI_BG,
        fg=UI_FG,
        activebackground=UI_BG,
        activeforeground=UI_FG,
        selectcolor="#3d7be0",
        **kwargs,
    )


def tk_option_menu(parent, variable, values, width=12):
    menu = tk.OptionMenu(parent, variable, *values)
    menu.configure(
        width=width,
        bg=UI_ENTRY_BG,
        fg=UI_FG,
        activebackground=UI_ACTIVE_BG,
        activeforeground=UI_FG,
        highlightthickness=1,
        highlightbackground="#555555",
        relief=tk.SOLID,
    )
    menu["menu"].configure(bg=UI_ENTRY_BG, fg=UI_FG, activebackground=UI_ACTIVE_BG, activeforeground=UI_FG)
    return menu































def maybe_export_cpa_xai_after_success(email, password, sso="", log_callback=None, cancel_callback=None, page_override=None):
    if not bool(config.get("cpa_export_enabled", False)):
        return {"ok": False, "skipped": True, "reason": "disabled"}
    logger = log_callback or (lambda message: None)
    try:
        from cpa_export import export_cpa_xai_for_account
    except Exception as exc:
        logger(f"[!] CPA 模块导入失败，已跳过 OIDC 导出: {exc}")
        return {"ok": False, "error": str(exc)}
    current_page = page_override
    if current_page is None:
        try:
            current_page = _registration_browser.page
        except Exception:
            current_page = None
    try:
        result = export_cpa_xai_for_account(
            email=email,
            password=password,
            page=current_page,
            sso=sso,
            config=config,
            log_callback=logger,
            cancel_callback=cancel_callback,
        )
    except Exception as exc:
        logger(f"[!] CPA OIDC 导出失败，账号已保留: {exc}")
        return {"ok": False, "error": str(exc)}
    if result.get("ok"):
        exported_path = result.get("hotload_path") or result.get("path") or ""
        suffix = f": {exported_path}" if exported_path else ""
        if result.get("warning") or result.get("partial") or result.get("cpa_copy_error"):
            detail = result.get("cpa_copy_error") or "后处理未完整完成"
            logger(f"[!] CPA OIDC 凭证已生成，但存在后处理警告{suffix}: {detail}")
        else:
            logger(f"[+] CPA OIDC 导出成功{suffix}")
    elif not result.get("skipped"):
        logger(f"[!] CPA OIDC 导出失败，账号已保留: {result.get('error') or result}")
    return result



def _save_mail_credential(email, credential, log_callback=None):
    from account_outputs import save_mail_credential
    try:
        base_dir = os.environ.get("GROK_REGISTER_DATA_DIR") or os.path.dirname(__file__)
        os.makedirs(base_dir, exist_ok=True)
        return save_mail_credential(base_dir, email, credential)
    except Exception as exc:
        log_exception("保存邮箱凭据失败", exc, log_callback)
        return False


def _append_account_line(path, email, password, sso):
    from account_outputs import append_account_line
    return append_account_line(path, email, password, sso)


def _queue_unsaved_account(path, payload, error, log_callback=None):
    from account_outputs import queue_unsaved_account
    try:
        return queue_unsaved_account(path, payload, error)
    except Exception as exc:
        log_exception("写入账号 pending 队列失败", exc, log_callback)
        return False


def retry_pending_file(pending_path, output_path=None, log_callback=None):
    from account_outputs import retry_pending_file as _retry_pending_file
    return _retry_pending_file(pending_path, output_path=output_path, log_callback=log_callback)


def _screen_registered_sso(sso, email, log_callback=None):
    _bind_sso_risk()
    return _sso_risk.ensure_sso_eligible(sso, email=email, log_callback=log_callback)


def resolve_registration_count(count, log_callback=None):
    requested = max(1, int(count))
    provider = str(config.get("email_provider", "") or "").strip().lower()
    if provider != "outlook":
        return requested
    from outlook_mailbox_pool import get_outlook_mailbox_pool_capacity
    available = get_outlook_mailbox_pool_capacity(config.get("outlook_accounts_file", ""))
    effective = min(requested, int(available))
    if effective < requested and log_callback:
        log_callback(
            "[*] Outlook 邮箱池有 %s 个有效账号；请求 %s 个，本次最多执行 %s 个"
            % (available, requested, effective)
        )
    return effective


def run_registration_common(count, log_callback, cancel_callback, accounts_output_file, observer):
    from registration_flow import RegistrationCallbacks, RegistrationOperations, run_batch
    from storage.account_service import persist_account, persist_account_status
    from storage.database import Database
    from storage.legacy_import import import_legacy_directory
    from registration_diagnostics import capture_failure_screenshot

    provider = str(config.get("email_provider", "") or "").strip().lower()
    task_outlook_runtime = None
    database = None
    registration_run_id = None

    try:
        if config.get("adspower_managed_cli_registration"):
            from adspower_registration import validate_runtime
            validate_runtime(config)
        database = Database(config.get("database_path") or "./data/grok-register.sqlite3")
        diagnostics_dir = os.path.join(
            os.path.dirname(os.path.abspath(database.path)), "diagnostics", "registration"
        )
        snapshot_keys = (
            "proxy_mode", "multi_thread_enabled", "multi_thread_workers", "enable_nsfw",
            "email_provider", "proxy_pool_endpoint_mode",
            "adspower_managed_cli_registration", "adspower_active_limit",
        )
        config_snapshot = {key: config.get(key) for key in snapshot_keys}
        registration_run_id = database.create_registration_run(max(1, int(count)), config_snapshot)

        imported_files = import_legacy_directory(
            database, os.path.dirname(os.path.abspath(accounts_output_file)), ""
        )
        for path, summary in imported_files:
            log_callback(
                "[*] 旧版账号文件导入: %s | 新增 %s | 重复 %s | 格式错误 %s"
                % (os.path.basename(path), summary.imported, summary.duplicates, summary.malformed)
            )

        effective_count = resolve_registration_count(count, log_callback=log_callback)
        if provider == "outlook":
            from outlook_mailbox_pool import create_outlook_task_runtime
            task_outlook_runtime = create_outlook_task_runtime(
                config.get("outlook_accounts_file", ""),
                log_callback=log_callback,
                cancelled_exception=RegistrationCancelled,
            )
            globals()["outlook_runtime"] = task_outlook_runtime
            effective_count = min(effective_count, task_outlook_runtime.count)
            _bind_mail_service()
        elif provider == "cloudmail":
            _bind_mail_service()
            _mail_service.cloudmail_preflight(log_callback=log_callback)

        database.update_registration_run(registration_run_id, requested_count=effective_count)

        def persist_record(account):
            return persist_account(
                database, accounts_output_file, account, provider, registration_run_id
            )

        def persist_status(account_id, pools, cpa, password, sso):
            return persist_account_status(
                database, account_id, pools, cpa, password=password, sso=sso
            )

        def record_attempt(attempt):
            database.create_registration_attempt(registration_run_id, **attempt)

        def capture_failure(attempt):
            return capture_failure_screenshot(
                _registration_browser.page,
                registration_run_id,
                attempt,
                log_callback=log_callback,
                screenshot_dir=diagnostics_dir,
            )

        def record_progress(batch, account, output):
            try:
                database.update_registration_run(
                    registration_run_id,
                    processed_count=batch.processed_count,
                    success_count=batch.success_count,
                    failed_count=batch.fail_count,
                    uncertain_count=batch.uncertain_count,
                    registered_unsaved_count=batch.registered_unsaved_count,
                    postprocess_warning_count=batch.postprocess_warning_count,
                    cancelled=bool(batch.cancelled),
                )
            except Exception as exc:
                log_callback("[!] 注册任务统计写入 SQLite 失败: %s" % exc)
            observer(batch, account, output)

        callbacks = RegistrationCallbacks(
            log=log_callback,
            cancelled=cancel_callback,
            record_attempt=record_attempt,
        )
        parallel_enabled = bool(config.get("multi_thread_enabled", False))
        parallel_workers = int(config.get("multi_thread_workers", 4) or 4)
        if parallel_enabled and parallel_workers > 1 and effective_count > 1:
            from registration_parallel import run_parallel_batch
            batch = run_parallel_batch(
                count=effective_count,
                callbacks=callbacks,
                observer=record_progress,
                runtime_namespace=globals(),
                accounts_output_file=accounts_output_file,
                workers=parallel_workers,
                enable_nsfw=bool(config.get("enable_nsfw", True)),
                cleanup_interval=MEMORY_CLEANUP_INTERVAL,
                max_slot_retry=3,
                max_mail_retry=3,
                persist_account_record=persist_record,
                persist_account_status=persist_status,
                registration_run_id=registration_run_id,
                diagnostics_dir=diagnostics_dir,
            )
        else:
            operations = RegistrationOperations(
                start_browser=lambda: start_browser(
                    log_callback=log_callback, cancel_callback=cancel_callback
                ),
                restart_browser=lambda: restart_browser(
                    log_callback=log_callback, cancel_callback=cancel_callback
                ),
                browser_missing=lambda: _registration_browser.browser is None,
                open_signup_page=lambda: open_signup_page(log_callback=log_callback, cancel_callback=cancel_callback),
                fill_email_and_submit=lambda: fill_email_and_submit(
                    log_callback=log_callback,
                    cancel_callback=cancel_callback,
                    on_mail_created=lambda email, token: _save_mail_credential(email, token, log_callback),
                ),
                save_mail_credential=lambda email, token: _save_mail_credential(email, token, log_callback),
                fill_code_and_submit=lambda email, token: fill_code_and_submit(email, token, log_callback=log_callback, cancel_callback=cancel_callback),
                fill_profile_and_submit=lambda: fill_profile_and_submit(log_callback=log_callback, cancel_callback=cancel_callback),
                wait_for_sso_cookie=lambda: wait_for_sso_cookie(log_callback=log_callback, cancel_callback=cancel_callback),
                enable_nsfw=lambda sso: enable_nsfw_for_token(sso, log_callback=log_callback),
                persist_account_line=lambda email, password, sso: _append_account_line(accounts_output_file, email, password, sso),
                persist_account_record=persist_record,
                persist_account_status=persist_status,
                capture_failure_diagnostics=capture_failure,
                queue_unsaved_result=lambda payload, error: _queue_unsaved_account(accounts_output_file, payload, error, log_callback),
                add_tokens=lambda sso, email: add_token_to_grok2api_pools(sso, email=email, log_callback=log_callback),
                export_cpa=lambda email, password, sso: maybe_export_cpa_xai_after_success(
                    email=email, password=password, sso=sso,
                    log_callback=log_callback, cancel_callback=cancel_callback,
                ),
                cleanup=lambda reason: cleanup_runtime_memory(log_callback=log_callback, reason=reason),
                sleep=lambda seconds: sleep_with_cancel(seconds, cancel_callback),
                cancelled_exception=RegistrationCancelled,
                retry_exception=AccountRetryNeeded,
                internal_stage_markers=True,
                screen_sso=lambda sso, email: _screen_registered_sso(sso, email, log_callback),
            )
            batch = run_batch(
                count=effective_count,
                callbacks=callbacks,
                observer=record_progress,
                ops=operations,
                enable_nsfw=bool(config.get("enable_nsfw", True)),
                cleanup_interval=MEMORY_CLEANUP_INTERVAL,
                max_slot_retry=3,
                max_mail_retry=3,
            )

        database.update_registration_run(
            registration_run_id,
            status="cancelled" if batch.cancelled else "completed",
            processed_count=batch.processed_count,
            success_count=batch.success_count,
            failed_count=batch.fail_count,
            uncertain_count=batch.uncertain_count,
            registered_unsaved_count=batch.registered_unsaved_count,
            postprocess_warning_count=batch.postprocess_warning_count,
            cancelled=bool(batch.cancelled),
            finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        return batch
    except Exception as exc:
        if database is not None and registration_run_id is not None:
            try:
                database.update_registration_run(
                    registration_run_id,
                    status="failed",
                    finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    error_message=type(exc).__name__,
                )
            except Exception as persist_exc:
                log_callback("[!] 注册任务异常状态写入 SQLite 失败: %s" % persist_exc)
        raise
    finally:
        if task_outlook_runtime is not None:
            task_outlook_runtime.close()
            if globals().get("outlook_runtime") is task_outlook_runtime:
                globals().pop("outlook_runtime", None)


class GrokRegisterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Grok 注册助手")
        width, height, min_width, min_height = calculate_gui_window_size(
            self.root.winfo_screenwidth(),
            self.root.winfo_screenheight(),
        )
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(min_width, min_height)
        self.operation_lock = threading.Lock()
        self.is_running = False
        self.registration_starting = False
        self.proxy_test_running = False
        self.health_check_running = False
        self.batch_count = 0
        self.success_count = 0
        self.fail_count = 0
        self.uncertain_count = 0
        self.registered_unsaved_count = 0
        self.postprocess_warning_count = 0
        self.results = []
        self.stop_requested = False
        self.ui_queue = queue.Queue()
        self.accounts_output_file = ""
        self.setup_ui()
        self.root.after(50, self.process_ui_queue)

    def setup_ui(self):
        load_config()
        main_frame = tk.Frame(self.root, bg=UI_BG, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(0, weight=3, minsize=260)
        main_frame.grid_rowconfigure(3, weight=2, minsize=150)

        config_container = tk.LabelFrame(
            main_frame,
            text="配置",
            bg=UI_PANEL_BG,
            fg=UI_FG,
            padx=0,
            pady=0,
            relief=tk.GROOVE,
            borderwidth=1,
        )
        config_container.grid(row=0, column=0, sticky=tk.NSEW, pady=(0, 8))
        config_container.grid_columnconfigure(0, weight=1)
        config_container.grid_rowconfigure(0, weight=1)

        self.config_scroll = ScrollableFrame(
            config_container,
            bg=UI_PANEL_BG,
            canvas_height=440,
        )
        self.config_scroll.grid(row=0, column=0, sticky=tk.NSEW)
        self.config_canvas = self.config_scroll.canvas
        self.config_scrollbar = self.config_scroll.scrollbar
        config_frame = self.config_scroll.content
        self.config_frame = config_frame
        config_frame.grid_columnconfigure(1, weight=1, minsize=220)
        config_frame.grid_columnconfigure(3, weight=1, minsize=220)

        def add_label(row, column, text):
            tk_label(config_frame, text=text, bg=UI_PANEL_BG).grid(
                row=row,
                column=column,
                sticky=tk.W,
                padx=(0, 6),
                pady=3,
            )

        def add_field(widget, row, column, columnspan=1, sticky=tk.EW):
            widget.grid(
                row=row,
                column=column,
                columnspan=columnspan,
                sticky=sticky,
                padx=(0, 14),
                pady=3,
            )

        add_label(0, 0, "邮箱服务商:")
        self.email_provider_var = tk.StringVar(value=config.get("email_provider", "duckmail"))
        self.email_provider_combo = tk_option_menu(config_frame, self.email_provider_var, ["duckmail", "yyds", "cloudflare", "cloudmail", "outlook"], width=12)
        add_field(self.email_provider_combo, 0, 1, sticky=tk.W)

        add_label(0, 2, "注册数量:")
        self.count_var = tk.StringVar(value=str(config.get("register_count", 1)))
        self.count_spinbox = tk.Spinbox(
            config_frame,
            from_=1,
            to=2500,
            width=8,
            textvariable=self.count_var,
            bg=UI_ENTRY_BG,
            fg=UI_FG,
            insertbackground=UI_FG,
            buttonbackground=UI_BUTTON_BG,
            disabledbackground="#2f2f2f",
            disabledforeground=UI_MUTED_FG,
            relief=tk.SOLID,
        )
        add_field(self.count_spinbox, 0, 3, sticky=tk.W)

        add_label(1, 0, "注册选项:")
        self.nsfw_var = tk.BooleanVar(value=config.get("enable_nsfw", True))
        self.nsfw_check = tk_checkbutton(config_frame, text="注册后开启 NSFW", variable=self.nsfw_var)
        add_field(self.nsfw_check, 1, 1, sticky=tk.W)

        add_label(1, 2, "代理（可选）:")
        self.proxy_var = tk.StringVar(value=config.get("proxy", ""))
        self.proxy_entry = tk_entry(config_frame, textvariable=self.proxy_var, width=34)
        add_field(self.proxy_entry, 1, 3)

        add_label(2, 0, "DuckMail API Key:")
        self.api_key_var = tk.StringVar(value=config.get("duckmail_api_key", ""))
        self.api_key_entry = tk_entry(config_frame, textvariable=self.api_key_var, width=34)
        add_field(self.api_key_entry, 2, 1)

        add_label(2, 2, "Cloudflare 鉴权模式:")
        self.cloudflare_auth_mode_var = tk.StringVar(value=config.get("cloudflare_auth_mode", "none"))
        self.cloudflare_auth_mode_combo = tk_option_menu(
            config_frame, self.cloudflare_auth_mode_var, ["query-key", "bearer", "x-api-key", "x-admin-auth", "none"], width=12
        )
        add_field(self.cloudflare_auth_mode_combo, 2, 3, sticky=tk.W)

        add_label(3, 0, "Cloudflare API Base:")
        self.cloudflare_api_base_var = tk.StringVar(value=config.get("cloudflare_api_base", ""))
        self.cloudflare_api_base_entry = tk_entry(config_frame, textvariable=self.cloudflare_api_base_var, width=72)
        add_field(self.cloudflare_api_base_entry, 3, 1, columnspan=3)

        add_label(4, 0, "Cloudflare API Key:")
        self.cloudflare_api_key_var = tk.StringVar(value=config.get("cloudflare_api_key", ""))
        self.cloudflare_api_key_entry = tk_entry(config_frame, textvariable=self.cloudflare_api_key_var, width=34)
        add_field(self.cloudflare_api_key_entry, 4, 1)

        add_label(4, 2, "CF 路径:")
        self.cloudflare_paths_var = tk.StringVar(
            value=",".join(
                [
                    config.get("cloudflare_path_domains", "/api/domains"),
                    config.get("cloudflare_path_accounts", "/api/new_address"),
                    config.get("cloudflare_path_token", "/api/token"),
                    config.get("cloudflare_path_messages", "/api/mails"),
                ]
            )
        )
        self.cloudflare_paths_entry = tk_entry(config_frame, textvariable=self.cloudflare_paths_var, width=34)
        add_field(self.cloudflare_paths_entry, 4, 3)

        add_label(5, 0, "Cloud Mail API Base:")
        self.cloudmail_api_base_var = tk.StringVar(value=config.get("cloudmail_api_base", ""))
        self.cloudmail_api_base_entry = tk_entry(config_frame, textvariable=self.cloudmail_api_base_var, width=34)
        add_field(self.cloudmail_api_base_entry, 5, 1)

        add_label(5, 2, "Cloud Mail 域名:")
        self.cloudmail_domains_var = tk.StringVar(value=config.get("cloudmail_domains", ""))
        self.cloudmail_domains_entry = tk_entry(config_frame, textvariable=self.cloudmail_domains_var, width=34)
        add_field(self.cloudmail_domains_entry, 5, 3)

        add_label(6, 0, "Cloud Mail Public Token:")
        self.cloudmail_public_token_var = tk.StringVar(value=config.get("cloudmail_public_token", ""))
        self.cloudmail_public_token_entry = tk_entry(config_frame, textvariable=self.cloudmail_public_token_var, width=72)
        add_field(self.cloudmail_public_token_entry, 6, 1, columnspan=3)

        add_label(7, 0, "grok2api 本地入池:")
        self.grok2api_local_auto_var = tk.BooleanVar(value=bool(config.get("grok2api_auto_add_local", True)))
        self.grok2api_local_auto_check = tk_checkbutton(config_frame, variable=self.grok2api_local_auto_var)
        add_field(self.grok2api_local_auto_check, 7, 1, sticky=tk.W)

        add_label(7, 2, "grok2api 池名:")
        self.grok2api_pool_name_var = tk.StringVar(value=str(config.get("grok2api_pool_name", "ssoBasic")))
        self.grok2api_pool_name_combo = tk_option_menu(
            config_frame, self.grok2api_pool_name_var, ["ssoBasic", "ssoSuper"], width=12
        )
        add_field(self.grok2api_pool_name_combo, 7, 3, sticky=tk.W)

        add_label(8, 0, "本地 token.json:")
        self.grok2api_local_file_var = tk.StringVar(value=str(config.get("grok2api_local_token_file", "")))
        self.grok2api_local_file_entry = tk_entry(config_frame, textvariable=self.grok2api_local_file_var, width=72)
        add_field(self.grok2api_local_file_entry, 8, 1, columnspan=3)

        add_label(9, 0, "grok2api 远端入池:")
        self.grok2api_remote_auto_var = tk.BooleanVar(value=bool(config.get("grok2api_auto_add_remote", False)))
        self.grok2api_remote_auto_check = tk_checkbutton(config_frame, variable=self.grok2api_remote_auto_var)
        add_field(self.grok2api_remote_auto_check, 9, 1, sticky=tk.W)

        add_label(9, 2, "SSO 风控:")
        self.sso_risk_var = tk.BooleanVar(value=bool(config.get("sso_risk_gate_enabled", True)))
        self.sso_risk_check = tk_checkbutton(config_frame, text="入库前筛查 botFlag/policy", variable=self.sso_risk_var)
        add_field(self.sso_risk_check, 9, 3, sticky=tk.W)

        add_label(10, 0, "grok2api 远端 Base:")
        self.grok2api_remote_base_var = tk.StringVar(value=str(config.get("grok2api_remote_base", "")))
        self.grok2api_remote_base_entry = tk_entry(config_frame, textvariable=self.grok2api_remote_base_var, width=72)
        add_field(self.grok2api_remote_base_entry, 10, 1, columnspan=3)

        add_label(11, 0, "grok2api 远端 app_key:")
        self.grok2api_remote_key_var = tk.StringVar(value=str(config.get("grok2api_remote_app_key", "")))
        self.grok2api_remote_key_entry = tk_entry(config_frame, textvariable=self.grok2api_remote_key_var, width=72)
        add_field(self.grok2api_remote_key_entry, 11, 1, columnspan=3)

        add_label(12, 0, "新版管理员账号:")
        self.grok2api_remote_username_var = tk.StringVar(value=str(config.get("grok2api_remote_admin_username", "")))
        self.grok2api_remote_username_entry = tk_entry(config_frame, textvariable=self.grok2api_remote_username_var, width=34)
        add_field(self.grok2api_remote_username_entry, 12, 1)

        add_label(12, 2, "新版管理员密码:")
        self.grok2api_remote_password_var = tk.StringVar(value=str(config.get("grok2api_remote_admin_password", "")))
        self.grok2api_remote_password_entry = tk_entry(config_frame, textvariable=self.grok2api_remote_password_var, width=34, show="*")
        add_field(self.grok2api_remote_password_entry, 12, 3)

        add_label(13, 0, "OIDC / CPA:")
        self.cpa_export_var = tk.BooleanVar(value=bool(config.get("cpa_export_enabled", False)))
        self.cpa_export_check = tk_checkbutton(config_frame, text="注册成功后导出 CPA xAI OIDC", variable=self.cpa_export_var)
        add_field(self.cpa_export_check, 13, 1, sticky=tk.W)

        add_label(13, 2, "CPA 输出目录:")
        self.cpa_auth_dir_var = tk.StringVar(value=str(config.get("cpa_auth_dir", "./cpa_auths")))
        self.cpa_auth_dir_entry = tk_entry(config_frame, textvariable=self.cpa_auth_dir_var, width=34)
        add_field(self.cpa_auth_dir_entry, 13, 3)

        add_label(14, 0, "并发注册:")
        self.multi_thread_var = tk.BooleanVar(value=bool(config.get("multi_thread_enabled", False)))
        self.multi_thread_check = tk_checkbutton(
            config_frame,
            text="启用多线程",
            variable=self.multi_thread_var,
            command=self._sync_multithread_controls,
        )
        add_field(self.multi_thread_check, 14, 1, sticky=tk.W)
        add_label(14, 2, "线程数:")
        self.multi_thread_workers_var = tk.StringVar(value=str(config.get("multi_thread_workers", 4)))
        self.multi_thread_workers_spinbox = tk.Spinbox(
            config_frame,
            from_=1,
            to=8,
            width=8,
            textvariable=self.multi_thread_workers_var,
            bg=UI_ENTRY_BG,
            fg=UI_FG,
            insertbackground=UI_FG,
            buttonbackground=UI_BUTTON_BG,
            disabledbackground="#2f2f2f",
            disabledforeground=UI_MUTED_FG,
            relief=tk.SOLID,
        )
        add_field(self.multi_thread_workers_spinbox, 14, 3, sticky=tk.W)
        self._sync_multithread_controls()

        add_label(15, 0, "代理模式:")
        self.proxy_mode_var = tk.StringVar(value=str(config.get("proxy_mode", "auto")))
        self.proxy_mode_combo = tk_option_menu(config_frame, self.proxy_mode_var, ["auto", "direct", "single", "pool"], width=12)
        add_field(self.proxy_mode_combo, 15, 1, sticky=tk.W)
        add_label(15, 2, "代理池回退:")
        self.proxy_fallback_var = tk.StringVar(value=str(config.get("proxy_fallback", "none")))
        self.proxy_fallback_combo = tk_option_menu(config_frame, self.proxy_fallback_var, ["none", "direct", "single"], width=12)
        add_field(self.proxy_fallback_combo, 15, 3, sticky=tk.W)

        add_label(16, 0, "代理池文件:")
        self.proxy_pool_file_var = tk.StringVar(value=str(config.get("proxy_pool_file", "")))
        self.proxy_pool_file_entry = tk_entry(config_frame, textvariable=self.proxy_pool_file_var, width=34)
        add_field(self.proxy_pool_file_entry, 16, 1)
        add_label(16, 2, "节点类型:")
        self.proxy_endpoint_mode_var = tk.StringVar(value=str(config.get("proxy_pool_endpoint_mode", "auto")))
        self.proxy_endpoint_mode_combo = tk_option_menu(config_frame, self.proxy_endpoint_mode_var, ["auto", "fixed", "rotating"], width=12)
        add_field(self.proxy_endpoint_mode_combo, 16, 3, sticky=tk.W)

        add_label(17, 0, "代理订阅 URL:")
        self.proxy_subscription_var = tk.StringVar(value=str(config.get("proxy_pool_subscription_url", "")))
        self.proxy_subscription_entry = tk_entry(config_frame, textvariable=self.proxy_subscription_var, width=72)
        add_field(self.proxy_subscription_entry, 17, 1, columnspan=3)

        add_label(18, 0, "单节点并发:")
        self.proxy_capacity_var = tk.StringVar(value=str(config.get("proxy_pool_max_concurrent_per_node", 1)))
        self.proxy_capacity_spinbox = tk.Spinbox(config_frame, from_=1, to=64, width=8, textvariable=self.proxy_capacity_var, bg=UI_ENTRY_BG, fg=UI_FG, insertbackground=UI_FG, buttonbackground=UI_BUTTON_BG, relief=tk.SOLID)
        add_field(self.proxy_capacity_spinbox, 18, 1, sticky=tk.W)
        self.proxy_test_btn = tk_button(config_frame, text="测试代理池", command=self.test_proxy_pool)
        add_field(self.proxy_test_btn, 18, 3, sticky=tk.W)

        add_label(19, 0, "高级协议后端:")
        self.proxy_protocol_backend_var = tk.StringVar(value=str(config.get("proxy_protocol_backend", "auto")))
        self.proxy_protocol_backend_combo = tk_option_menu(config_frame, self.proxy_protocol_backend_var, ["auto", "sing-box", "native-only"], width=12)
        add_field(self.proxy_protocol_backend_combo, 19, 1, sticky=tk.W)
        add_label(19, 2, "sing-box 路径:")
        self.proxy_singbox_path_var = tk.StringVar(value=str(config.get("proxy_singbox_path", "")))
        self.proxy_singbox_path_entry = tk_entry(config_frame, textvariable=self.proxy_singbox_path_var, width=34)
        add_field(self.proxy_singbox_path_entry, 19, 3)

        add_label(20, 0, "协议启动超时(秒):")
        self.proxy_protocol_start_timeout_var = tk.StringVar(value=str(config.get("proxy_protocol_start_timeout_sec", 10)))
        self.proxy_protocol_start_timeout_spinbox = tk.Spinbox(config_frame, from_=3, to=60, width=8, textvariable=self.proxy_protocol_start_timeout_var, bg=UI_ENTRY_BG, fg=UI_FG, insertbackground=UI_FG, buttonbackground=UI_BUTTON_BG, relief=tk.SOLID)
        add_field(self.proxy_protocol_start_timeout_spinbox, 20, 1, sticky=tk.W)

        add_label(21, 0, "YYDS API Key:")
        self.yyds_api_key_var = tk.StringVar(value=str(config.get("yyds_api_key", "")))
        self.yyds_api_key_entry = tk_entry(config_frame, textvariable=self.yyds_api_key_var, width=34, show="*")
        add_field(self.yyds_api_key_entry, 21, 1)

        add_label(21, 2, "YYDS JWT:")
        self.yyds_jwt_var = tk.StringVar(value=str(config.get("yyds_jwt", "")))
        self.yyds_jwt_entry = tk_entry(config_frame, textvariable=self.yyds_jwt_var, width=34, show="*")
        add_field(self.yyds_jwt_entry, 21, 3)

        add_label(22, 0, "Outlook 邮箱池:")
        self.outlook_accounts_file_var = tk.StringVar(
            value=str(config.get("outlook_accounts_file", "./output/mailboxes/outlook-accounts.txt"))
        )
        self.outlook_accounts_file_entry = tk_entry(
            config_frame, textvariable=self.outlook_accounts_file_var, width=34
        )
        add_field(self.outlook_accounts_file_entry, 22, 1)
        self.outlook_pool_btn = tk_button(
            config_frame, text="管理 Outlook 邮箱池", command=self.manage_outlook_mailbox_pool
        )
        add_field(self.outlook_pool_btn, 22, 3, sticky=tk.W)

        btn_frame = tk.Frame(main_frame, bg=UI_BG)
        btn_frame.grid(row=1, column=0, sticky=tk.EW, pady=(0, 6))
        self.start_btn = tk_button(btn_frame, text="开始注册", command=self.start_registration)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn = tk_button(btn_frame, text="停止", command=self.stop_registration, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        self.clear_btn = tk_button(btn_frame, text="清空日志", command=self.clear_log)
        self.clear_btn.pack(side=tk.LEFT, padx=5)
        self.health_check_btn = tk_button(
            btn_frame, text="静态依赖检查",
            command=lambda: self.run_dependency_check(connectivity=False),
        )
        self.health_check_btn.pack(side=tk.LEFT, padx=5)
        self.health_connectivity_btn = tk_button(
            btn_frame, text="联网依赖检查",
            command=lambda: self.run_dependency_check(connectivity=True),
        )
        self.health_connectivity_btn.pack(side=tk.LEFT, padx=5)

        status_frame = tk.Frame(main_frame, bg=UI_BG)
        status_frame.grid(row=2, column=0, sticky=tk.EW, pady=(0, 6))
        self.status_var = tk.StringVar(value="就绪")
        tk_label(status_frame, text="状态: ").pack(side=tk.LEFT)
        self.status_label = tk.Label(status_frame, textvariable=self.status_var, bg=UI_BG, fg="green")
        self.status_label.pack(side=tk.LEFT)
        self.stats_var = tk.StringVar(value="成功: 0 | 失败: 0 | 结果不确定: 0 | 待恢复: 0 | 后处理警告: 0")
        tk.Label(status_frame, textvariable=self.stats_var, bg=UI_BG, fg=UI_FG).pack(side=tk.RIGHT)
        log_frame = tk.LabelFrame(
            main_frame,
            text="日志",
            bg=UI_PANEL_BG,
            fg=UI_FG,
            padx=5,
            pady=5,
            relief=tk.GROOVE,
            borderwidth=1,
        )
        log_frame.grid(row=3, column=0, sticky=tk.NSEW)
        self.log_frame = log_frame
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(0, weight=1)
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=18,
            width=60,
            bg="#111111",
            fg="#f5f5f5",
            insertbackground="#f5f5f5",
            selectbackground="#345a8a",
            selectforeground="#ffffff",
            relief=tk.SOLID,
            borderwidth=1,
            highlightthickness=1,
            highlightbackground="#555555",
        )
        self.log_text.grid(row=0, column=0, sticky=tk.NSEW)
        self.log("[*] GUI 已就绪，配置已加载")
        self.log(f"[*] 当前邮箱服务商: {self.email_provider_var.get()} | 注册数量: {self.count_var.get()}")

    def process_ui_queue(self):
        log_lines = []
        try:
            for _ in range(200):
                event = self.ui_queue.get_nowait()
                kind = event[0]
                if kind == "log":
                    log_lines.append(event[1] + "\n")
                elif kind == "clear_log":
                    log_lines.clear()
                    self.log_text.delete(1.0, tk.END)
                elif kind == "stats":
                    self.stats_var.set(
                        f"成功: {event[1]} | 失败: {event[2]} | 结果不确定: {event[3]} | "
                        f"待恢复: {event[4]} | 后处理警告: {event[5]}"
                    )
                elif kind in ("running", "proxy_test", "health_check"):
                    with self.operation_lock:
                        running = bool(self.is_running or self.registration_starting)
                        testing = bool(self.proxy_test_running)
                        checking = bool(self.health_check_running)
                    busy = running or testing or checking
                    self.start_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
                    self.proxy_test_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
                    self.health_check_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
                    self.health_connectivity_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
                    self.stop_btn.config(state=tk.NORMAL if self.is_running else tk.DISABLED)
                    if running:
                        status = "运行中..."
                    elif testing:
                        status = "测试代理池..."
                    elif checking:
                        status = "依赖健康检查..."
                    else:
                        status = "就绪"
                    self.status_var.set(status)
                    self.status_label.config(foreground="blue" if busy else "green")
                elif kind == "error":
                    messagebox.showerror(event[1], event[2])
        except queue.Empty:
            pass
        except Exception as exc:
            print(f"[!] UI 队列处理失败: {exc}", file=sys.stderr)
        finally:
            if log_lines:
                self.log_text.insert(tk.END, "".join(log_lines))
                last_line = int(self.log_text.index("end-1c").split(".")[0])
                if last_line > 3000:
                    self.log_text.delete("1.0", f"{last_line - 3000}.0")
                self.log_text.see(tk.END)
            try:
                self.root.after(50, self.process_ui_queue)
            except Exception:
                pass

    def log(self, message):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}"
        print(line, flush=True)
        self.ui_queue.put(("log", line))

    def clear_log(self):
        self.ui_queue.put(("clear_log",))

    def update_stats(self):
        self.ui_queue.put((
            "stats",
            self.success_count,
            self.fail_count,
            self.uncertain_count,
            self.registered_unsaved_count,
            self.postprocess_warning_count,
        ))

    def _set_running_ui(self, running):
        with self.operation_lock:
            self.is_running = bool(running)
            current = self.is_running
        self.ui_queue.put(("running", current))


    def should_stop(self):
        return self.stop_requested or not self.is_running

    def _reset_batch_counters(self):
        self.success_count = 0
        self.fail_count = 0
        self.uncertain_count = 0
        self.registered_unsaved_count = 0
        self.postprocess_warning_count = 0

    def _sync_multithread_controls(self):
        if not hasattr(self, "multi_thread_workers_spinbox"):
            return
        state = tk.NORMAL if bool(self.multi_thread_var.get()) else tk.DISABLED
        self.multi_thread_workers_spinbox.config(state=state)

    def _health_config_from_ui(self):
        candidate = dict(config)
        candidate.update({
            "email_provider": self.email_provider_var.get().strip() or "duckmail",
            "duckmail_api_key": self.api_key_var.get().strip(),
            "yyds_api_key": self.yyds_api_key_var.get().strip(),
            "yyds_jwt": self.yyds_jwt_var.get().strip(),
            "cloudflare_api_base": self.cloudflare_api_base_var.get().strip(),
            "cloudflare_api_key": self.cloudflare_api_key_var.get().strip(),
            "cloudflare_auth_mode": self.cloudflare_auth_mode_var.get().strip() or "none",
            "cloudmail_api_base": self.cloudmail_api_base_var.get().strip(),
            "cloudmail_public_token": self.cloudmail_public_token_var.get().strip(),
            "cloudmail_domains": self.cloudmail_domains_var.get().strip(),
            "outlook_accounts_file": (
                self.outlook_accounts_file_var.get().strip()
                or "./output/mailboxes/outlook-accounts.txt"
            ),
            "proxy": self.proxy_var.get().strip(),
            "proxy_mode": self.proxy_mode_var.get().strip() or "auto",
            "proxy_fallback": self.proxy_fallback_var.get().strip() or "none",
            "proxy_pool_file": self.proxy_pool_file_var.get().strip(),
            "proxy_pool_subscription_url": self.proxy_subscription_var.get().strip(),
            "proxy_pool_endpoint_mode": self.proxy_endpoint_mode_var.get().strip() or "auto",
            "proxy_pool_max_concurrent_per_node": int(self.proxy_capacity_var.get()),
            "proxy_protocol_backend": self.proxy_protocol_backend_var.get().strip() or "auto",
            "proxy_singbox_path": self.proxy_singbox_path_var.get().strip(),
            "proxy_protocol_start_timeout_sec": int(self.proxy_protocol_start_timeout_var.get()),
            "grok2api_auto_add_local": bool(self.grok2api_local_auto_var.get()),
            "grok2api_local_token_file": self.grok2api_local_file_var.get().strip(),
            "grok2api_pool_name": self.grok2api_pool_name_var.get().strip() or "ssoBasic",
            "grok2api_auto_add_remote": bool(self.grok2api_remote_auto_var.get()),
            "grok2api_remote_base": self.grok2api_remote_base_var.get().strip(),
            "grok2api_remote_app_key": self.grok2api_remote_key_var.get().strip(),
            "grok2api_remote_admin_username": self.grok2api_remote_username_var.get().strip(),
            "grok2api_remote_admin_password": self.grok2api_remote_password_var.get(),
            "cpa_export_enabled": bool(self.cpa_export_var.get()),
            "cpa_auth_dir": self.cpa_auth_dir_var.get().strip() or "./cpa_auths",
        })
        paths = [value.strip() for value in self.cloudflare_paths_var.get().split(",") if value.strip()]
        if len(paths) >= 4:
            candidate.update({
                "cloudflare_path_domains": paths[0] if paths[0].startswith("/") else "/" + paths[0],
                "cloudflare_path_accounts": paths[1] if paths[1].startswith("/") else "/" + paths[1],
                "cloudflare_path_token": paths[2] if paths[2].startswith("/") else "/" + paths[2],
                "cloudflare_path_messages": paths[3] if paths[3].startswith("/") else "/" + paths[3],
            })
        return candidate

    def run_dependency_check(self, connectivity=False):
        with self.operation_lock:
            if self.is_running or self.registration_starting:
                reason = "[!] 注册任务启动或运行期间不能执行依赖检查"
            elif self.proxy_test_running:
                reason = "[!] 代理池测试正在运行"
            elif self.health_check_running:
                reason = "[!] 依赖健康检查正在运行"
            else:
                reason = ""
                self.health_check_running = True
        if reason:
            self.log(reason)
            return

        try:
            candidate = self._health_config_from_ui()
        except (ValueError, TypeError) as exc:
            with self.operation_lock:
                self.health_check_running = False
            self.log("[!] 无法读取当前配置: %s" % exc)
            return
        self.ui_queue.put(("health_check", True))

        def worker():
            try:
                from preflight import run_health_checks

                result = run_health_checks(
                    candidate, connectivity=connectivity, log_callback=self.log
                )
                label = "联网" if connectivity else "静态"
                self.log("[*] %s依赖检查结果:" % label)
                for item in result["checks"]:
                    requirement = "必需" if item["required"] else "可选"
                    self.log(
                        "[%s] %s（%s）: %s"
                        % (item["status"], item["name"], requirement, item["message"])
                    )
                self.log(
                    "[*] Result: %s | errors=%s warnings=%s"
                    % (result["result"], result["error_count"], result["warning_count"])
                )
            except Exception as exc:
                self.log("[!] 依赖检查失败: %s" % exc)
            finally:
                with self.operation_lock:
                    self.health_check_running = False
                self.ui_queue.put(("health_check", False))

        thread = threading.Thread(
            target=worker, name="dependency-health-check", daemon=True
        )
        try:
            thread.start()
        except Exception:
            with self.operation_lock:
                self.health_check_running = False
            self.ui_queue.put(("health_check", False))
            raise

    def manage_outlook_mailbox_pool(self):
        from outlook_mailbox_pool import (
            inspect_outlook_mailbox_pool, load_outlook_mailbox_pool,
            probe_outlook_mailbox_pool_data, save_outlook_mailbox_pool,
        )
        path = self.outlook_accounts_file_var.get().strip() or "./output/mailboxes/outlook-accounts.txt"
        self.outlook_accounts_file_var.set(path)
        window = tk.Toplevel(self.root)
        window.title("Outlook 邮箱池")
        window.geometry("860x560")
        window.configure(bg=UI_BG)
        window.transient(self.root)

        tk_label(
            window,
            text="每行格式: email----password----clientId----refreshToken----auto/imap/graph",
        ).pack(anchor=tk.W, padx=12, pady=(12, 4))
        tk_label(window, text="文件: %s" % path, fg=UI_MUTED_FG).pack(
            anchor=tk.W, padx=12, pady=(0, 8)
        )
        editor = scrolledtext.ScrolledText(
            window,
            bg="#111111", fg=UI_FG, insertbackground=UI_FG,
            height=24, wrap=tk.NONE, undo=True,
        )
        editor.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))
        status_var = tk.StringVar(value="")
        tk_label(window, textvariable=status_var, fg=UI_MUTED_FG).pack(
            anchor=tk.W, padx=12, pady=(0, 8)
        )

        def update_summary(_event=None):
            summary = inspect_outlook_mailbox_pool(editor.get("1.0", tk.END))
            status_var.set(
                "有效: %s | 无效: %s | 重复: %s"
                % (summary["count"], summary["invalid"], len(summary["duplicates"]))
            )

        def save_pool():
            try:
                summary = save_outlook_mailbox_pool(path, editor.get("1.0", tk.END))
                update_summary()
                self.log("[*] Outlook 邮箱池已保存: %s 个账号" % summary["count"])
            except Exception as exc:
                messagebox.showerror("Outlook 邮箱池保存失败", str(exc), parent=window)

        def load_pool():
            try:
                current = load_outlook_mailbox_pool(path)
                editor.delete("1.0", tk.END)
                editor.insert("1.0", current.get("data", ""))
                update_summary()
            except Exception as exc:
                status_var.set("读取失败: %s" % exc)

        def test_pool():
            if self.is_running or self.registration_starting:
                messagebox.showwarning(
                    "Outlook 邮箱池测试", "注册任务启动或运行期间不能测试邮箱池", parent=window
                )
                return
            data = editor.get("1.0", tk.END)
            status_var.set("正在测试 Outlook 邮箱访问能力…")

            def worker():
                try:
                    summary = probe_outlook_mailbox_pool_data(data)
                except Exception as exc:
                    def show_error(error=str(exc)):
                        status_var.set("测试失败: %s" % error)
                        messagebox.showerror("Outlook 邮箱池测试失败", error, parent=window)
                    window.after(0, show_error)
                    return

                def show_result():
                    status_var.set(
                        "健康: %s/%s | IMAP: %s | Graph: %s"
                        % (summary["healthy"], summary["count"], summary["imap"], summary["graph"])
                    )
                    lines = []
                    for item in summary["results"]:
                        imap_state = "OK" if item["imap"]["ok"] else "FAIL"
                        graph_state = "OK" if item["graph"]["ok"] else "FAIL"
                        lines.append(
                            "%s [%s] IMAP=%s Graph=%s"
                            % (item["email"], item["mode"], imap_state, graph_state)
                        )
                    messagebox.showinfo(
                        "Outlook 邮箱池测试",
                        "健康: %s/%s\n\n%s"
                        % (summary["healthy"], summary["count"], "\n".join(lines[:100])),
                        parent=window,
                    )
                window.after(0, show_result)

            threading.Thread(target=worker, name="outlook-mailbox-gui-test", daemon=True).start()

        editor.bind("<KeyRelease>", update_summary)
        load_pool()
        buttons = tk.Frame(window, bg=UI_BG)
        buttons.pack(fill=tk.X, padx=12, pady=(0, 12))
        tk_button(buttons, text="保存邮箱池", command=save_pool).pack(side=tk.LEFT)
        tk_button(buttons, text="重新加载", command=load_pool).pack(side=tk.LEFT, padx=(8, 0))
        tk_button(buttons, text="测试邮箱池", command=test_pool).pack(side=tk.LEFT, padx=(8, 0))
        tk_button(buttons, text="关闭", command=window.destroy).pack(side=tk.RIGHT)

    def test_proxy_pool(self):
        with self.operation_lock:
            if self.is_running or self.registration_starting:
                reason = "[!] 注册任务启动或运行期间不能手动测试代理池"
            elif self.proxy_test_running:
                reason = "[!] 代理池测试已在运行"
            elif self.health_check_running:
                reason = "[!] 依赖健康检查正在运行"
            else:
                reason = ""
                self.proxy_test_running = True
        if reason:
            self.log(reason)
            return
        self.ui_queue.put(("proxy_test", True))

        def worker():
            try:
                candidate = dict(config)
                candidate.update({
                    "proxy_mode": self.proxy_mode_var.get().strip() or "auto",
                    "proxy": self.proxy_var.get().strip(),
                    "proxy_fallback": self.proxy_fallback_var.get().strip() or "none",
                    "proxy_pool_file": self.proxy_pool_file_var.get().strip(),
                    "proxy_pool_subscription_url": self.proxy_subscription_var.get().strip(),
                    "proxy_pool_endpoint_mode": self.proxy_endpoint_mode_var.get().strip() or "auto",
                    "proxy_pool_max_concurrent_per_node": int(self.proxy_capacity_var.get()),
                    "proxy_protocol_backend": self.proxy_protocol_backend_var.get().strip() or "auto",
                    "proxy_singbox_path": self.proxy_singbox_path_var.get().strip(),
                    "proxy_protocol_start_timeout_sec": int(self.proxy_protocol_start_timeout_var.get()),
                })
                candidate = validate_config_structure(candidate)
                from proxy_pool import get_manager, reset_manager
                try:
                    reset_manager()
                except Exception:
                    pass
                manager = get_manager(config=candidate, log=self.log)
                manager.reload_sources(force=True)
                results = manager.probe_all(force=True) if manager.managed else []
                healthy = sum(1 for item in results if item.get("status") == "healthy")
                self.log("[*] 代理池测试完成: %s/%s 个节点健康" % (healthy, len(results)))
            except Exception as exc:
                self.log("[!] 代理池测试失败: %s" % exc)
            finally:
                with self.operation_lock:
                    self.proxy_test_running = False
                self.ui_queue.put(("proxy_test", False))

        thread = threading.Thread(target=worker, name="proxy-pool-gui-test", daemon=True)
        try:
            thread.start()
        except Exception:
            with self.operation_lock:
                self.proxy_test_running = False
            self.ui_queue.put(("proxy_test", False))
            raise

    def start_registration(self):
        with self.operation_lock:
            if self.is_running or self.registration_starting:
                reason = "[!] 当前已有任务正在启动或运行"
            elif self.proxy_test_running:
                reason = "[!] 代理池测试进行中，暂不能启动注册"
            elif self.health_check_running:
                reason = "[!] 依赖检查进行中，暂不能启动注册"
            else:
                reason = ""
                self.registration_starting = True
        if reason:
            self.log(reason)
            return

        config["email_provider"] = self.email_provider_var.get().strip() or "duckmail"
        config["enable_nsfw"] = bool(self.nsfw_var.get())
        config["proxy"] = self.proxy_var.get().strip()
        config["proxy_mode"] = self.proxy_mode_var.get().strip() or "auto"
        config["proxy_fallback"] = self.proxy_fallback_var.get().strip() or "none"
        config["proxy_pool_file"] = self.proxy_pool_file_var.get().strip()
        config["proxy_pool_subscription_url"] = self.proxy_subscription_var.get().strip()
        config["proxy_pool_endpoint_mode"] = self.proxy_endpoint_mode_var.get().strip() or "auto"
        config["proxy_protocol_backend"] = self.proxy_protocol_backend_var.get().strip() or "auto"
        config["proxy_singbox_path"] = self.proxy_singbox_path_var.get().strip()
        config["duckmail_api_key"] = self.api_key_var.get().strip()
        config["yyds_api_key"] = self.yyds_api_key_var.get().strip()
        config["yyds_jwt"] = self.yyds_jwt_var.get().strip()
        config["cloudflare_api_base"] = self.cloudflare_api_base_var.get().strip()
        config["cloudflare_api_key"] = self.cloudflare_api_key_var.get().strip()
        config["cloudflare_auth_mode"] = self.cloudflare_auth_mode_var.get().strip() or "none"
        config["cloudmail_api_base"] = self.cloudmail_api_base_var.get().strip()
        config["cloudmail_public_token"] = self.cloudmail_public_token_var.get().strip()
        config["cloudmail_domains"] = self.cloudmail_domains_var.get().strip()
        config["outlook_accounts_file"] = (
            self.outlook_accounts_file_var.get().strip() or "./output/mailboxes/outlook-accounts.txt"
        )
        config["grok2api_auto_add_local"] = bool(self.grok2api_local_auto_var.get())
        config["grok2api_local_token_file"] = self.grok2api_local_file_var.get().strip()
        config["grok2api_pool_name"] = self.grok2api_pool_name_var.get().strip() or "ssoBasic"
        config["grok2api_auto_add_remote"] = bool(self.grok2api_remote_auto_var.get())
        config["grok2api_remote_base"] = self.grok2api_remote_base_var.get().strip()
        config["grok2api_remote_app_key"] = self.grok2api_remote_key_var.get().strip()
        config["grok2api_remote_admin_username"] = self.grok2api_remote_username_var.get().strip()
        config["grok2api_remote_admin_password"] = self.grok2api_remote_password_var.get()
        config["cpa_export_enabled"] = bool(self.cpa_export_var.get())
        config["cpa_auth_dir"] = self.cpa_auth_dir_var.get().strip() or "./cpa_auths"
        config["sso_risk_gate_enabled"] = bool(self.sso_risk_var.get())
        config["multi_thread_enabled"] = bool(self.multi_thread_var.get())
        raw_paths = [x.strip() for x in self.cloudflare_paths_var.get().split(",") if x.strip()]
        if len(raw_paths) >= 4:
            config["cloudflare_path_domains"] = raw_paths[0] if raw_paths[0].startswith("/") else ("/" + raw_paths[0])
            config["cloudflare_path_accounts"] = raw_paths[1] if raw_paths[1].startswith("/") else ("/" + raw_paths[1])
            config["cloudflare_path_token"] = raw_paths[2] if raw_paths[2].startswith("/") else ("/" + raw_paths[2])
            config["cloudflare_path_messages"] = raw_paths[3] if raw_paths[3].startswith("/") else ("/" + raw_paths[3])
        try:
            count = int(self.count_var.get())
            config["register_count"] = count
            config["multi_thread_workers"] = int(self.multi_thread_workers_var.get())
            config["proxy_pool_max_concurrent_per_node"] = int(self.proxy_capacity_var.get())
            config["proxy_protocol_start_timeout_sec"] = int(self.proxy_protocol_start_timeout_var.get())
            validated = validate_run_requirements(config)
            config.clear()
            config.update(validated)
            save_config()
            count = resolve_registration_count(count, log_callback=self.log)
        except (ValueError, ConfigError, RuntimeError) as exc:
            with self.operation_lock:
                self.registration_starting = False
            self.log(f"[!] 配置无效或保存失败: {exc}")
            return
        with self.operation_lock:
            self.registration_starting = False
            self.is_running = True
        self.stop_requested = False
        self._reset_batch_counters()
        self.results = []
        now = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.accounts_output_file = os.path.join(
            os.path.dirname(__file__), f"accounts_{now}.txt"
        )
        self.update_stats()
        self.ui_queue.put(("running", True))
        self.log(f"[*] 配置已保存，开始执行。目标数量: {count}")
        if config.get("multi_thread_enabled") and int(config.get("multi_thread_workers", 4)) > 1 and count > 1:
            actual_workers = min(count, int(config.get("multi_thread_workers", 4)))
            self.log(f"[*] 多线程注册已开启: 配置 {config.get('multi_thread_workers')} | 实际 {actual_workers}")
        else:
            self.log("[*] 多线程注册关闭，使用原串行流程")
        self.log(f"[*] 成功账号将实时保存到: {self.accounts_output_file}")
        threading.Thread(
            target=self.run_registration,
            args=(count,),
            daemon=True,
        ).start()

    def stop_registration(self):
        self.stop_requested = True
        self.log("[!] 用户停止注册")

    def run_registration(self, count):
        def observer(batch, account, output):
            self.success_count = batch.success_count
            self.fail_count = batch.fail_count
            self.uncertain_count = batch.uncertain_count
            self.registered_unsaved_count = batch.registered_unsaved_count
            self.postprocess_warning_count = batch.postprocess_warning_count
            if account is not None:
                self.results.append({"email": account.email, "sso": account.sso, "profile": account.profile, "output": output})
            self.update_stats()
        try:
            batch = run_registration_common(
                count=count,
                log_callback=self.log,
                cancel_callback=self.should_stop,
                accounts_output_file=self.accounts_output_file,
                observer=observer,
            )
            self.success_count = batch.success_count
            self.fail_count = batch.fail_count
            self.uncertain_count = batch.uncertain_count
            self.registered_unsaved_count = batch.registered_unsaved_count
            self.postprocess_warning_count = batch.postprocess_warning_count
            self.update_stats()
        except Exception as exc:
            log_exception("任务异常", exc, self.log)
        finally:
            self._set_running_ui(False)
            self.log("[*] 任务结束")




class CliStopController:
    def __init__(self):
        self.stop_requested = False

    def should_stop(self):
        return self.stop_requested

    def stop(self):
        self.stop_requested = True


def cli_log(message):
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}", flush=True)


def run_health_check_cli(connectivity=False):
    try:
        load_config()
    except ConfigError as exc:
        cli_log("[ERROR] Configuration: %s" % exc)
        cli_log("Result: Needs attention")
        return False

    from preflight import run_health_checks

    result = run_health_checks(
        dict(config), connectivity=connectivity, log_callback=cli_log
    )
    for item in result["checks"]:
        requirement = "required" if item["required"] else "optional"
        cli_log(
            "[%s] %s (%s): %s"
            % (item["status"], item["name"], requirement, item["message"])
        )
    cli_log(
        "Result: %s | errors=%s warnings=%s"
        % (result["result"], result["error_count"], result["warning_count"])
    )
    return result["ready"]


def run_registration_cli(count):
    controller = CliStopController()
    accounts_output_file = os.path.join(
        os.path.dirname(__file__),
        f"accounts_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
    )
    cli_log(f"[*] 终端模式启动，目标数量: {count}")
    cli_log(f"[*] 成功账号将实时保存到: {accounts_output_file}")
    last_stats = {"success": 0, "fail": 0, "pending": 0, "warnings": 0}
    def observer(batch, account, output):
        last_stats["success"] = batch.success_count
        last_stats["fail"] = batch.fail_count
        last_stats["pending"] = batch.registered_unsaved_count
        last_stats["warnings"] = batch.postprocess_warning_count
        cli_log(f"[*] 当前统计: 成功 {batch.success_count} | 失败 {batch.fail_count} | 待恢复 {batch.registered_unsaved_count} | 后处理警告 {batch.postprocess_warning_count}")
    try:
        batch = run_registration_common(
            count=count,
            log_callback=cli_log,
            cancel_callback=controller.should_stop,
            accounts_output_file=accounts_output_file,
            observer=observer,
        )
        last_stats["success"] = batch.success_count
        last_stats["fail"] = batch.fail_count
        last_stats["pending"] = batch.registered_unsaved_count
        last_stats["warnings"] = batch.postprocess_warning_count
    except KeyboardInterrupt:
        controller.stop()
        cli_log("[!] 收到 Ctrl+C，正在停止并清理")
    except Exception as exc:
        log_exception("任务异常", exc, cli_log)
    finally:
        cli_log(f"[*] 任务结束。成功 {last_stats['success']} | 失败 {last_stats['fail']} | 待恢复 {last_stats['pending']} | 后处理警告 {last_stats['warnings']}")


def main_cli():
    try:
        load_config()
    except ConfigError as exc:
        cli_log(f"[!] {exc}")
        return
    try:
        validated = validate_run_requirements(config)
        config.clear()
        config.update(validated)
    except ConfigError as exc:
        cli_log(f"[!] {exc}")
        return
    count = int(config.get("register_count", 1) or 1)
    try:
        count = resolve_registration_count(count, log_callback=cli_log)
    except Exception as exc:
        cli_log(f"[!] Outlook 邮箱池校验失败: {exc}")
        return
    cli_log("[*] CLI 已加载配置")
    cli_log(f"[*] 当前邮箱服务商: {config.get('email_provider', 'duckmail')} | 注册数量: {count}")
    if config.get("multi_thread_enabled") and int(config.get("multi_thread_workers", 4)) > 1 and count > 1:
        cli_log(f"[*] 多线程注册: 开启 | 配置线程 {config.get('multi_thread_workers')} | 实际线程 {min(count, int(config.get('multi_thread_workers', 4)))}")
    else:
        cli_log("[*] 多线程注册: 关闭（串行）")
    cli_log("[*] 输入 start 后开始；按 Ctrl+C 可强制停止")
    try:
        command = input("> ").strip().lower()
    except KeyboardInterrupt:
        cli_log("[!] 已取消")
        return
    if command != "start":
        cli_log("[!] 未输入 start，已退出")
        return
    run_registration_cli(count)


def main():
    if len(sys.argv) > 1 and sys.argv[1].strip().lower() in ("check", "health-check"):
        connectivity = "--connectivity" in sys.argv[2:]
        raise SystemExit(0 if run_health_check_cli(connectivity) else 1)
    if len(sys.argv) > 1 and sys.argv[1].strip().lower() == "retry-pending":
        if len(sys.argv) < 3:
            print("用法: python grok_register_ttk.py retry-pending <pending文件> [输出文件]", file=sys.stderr)
            return
        try:
            summary = retry_pending_file(
                sys.argv[2],
                output_path=sys.argv[3] if len(sys.argv) > 3 else None,
                log_callback=cli_log,
            )
            cli_log(
                f"[*] pending 恢复完成: 已恢复 {summary['restored']} | 剩余 {summary['remaining']} | 输出 {summary['output_path']}"
            )
        except Exception as exc:
            log_exception("pending 恢复失败", exc, cli_log)
        return
    if len(sys.argv) > 1 and sys.argv[1].strip().lower() in ("start", "cli", "--cli"):
        main_cli()
        return
    if not TK_AVAILABLE:
        print(f"[!] GUI 模式需要 Tkinter，但当前环境不可用: {TK_IMPORT_ERROR}", file=sys.stderr)
        print("[*] 可改用 CLI 模式: python grok_register_ttk.py cli", file=sys.stderr)
        print("[*] 依赖检查: python grok_register_ttk.py check [--connectivity]", file=sys.stderr)
        return
    root = tk.Tk()
    setup_light_theme(root)
    try:
        app = GrokRegisterGUI(root)
    except ConfigError as exc:
        print(f"[!] {exc}", file=sys.stderr)
        try:
            messagebox.showerror("配置错误", str(exc))
        except Exception:
            pass
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
