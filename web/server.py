#!/usr/bin/env python3
"""Local FastAPI control plane that reuses the existing registration engine."""
from __future__ import annotations

import collections
import datetime
import hashlib
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

import grok_register_ttk as engine
from . import auth as web_auth

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT / "frontend" / "dist"
FRONTEND_ASSETS = FRONTEND_DIST / "assets"
LOG_LIMIT = 2000
LOCAL_WEB_HOSTS = {"127.0.0.1", "localhost", "testserver", "::1"}


def _normalize_host(value: str) -> str:
    raw = str(value or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        return str(urlsplit(raw).hostname or "").lower()
    if raw.startswith("["):
        closing = raw.find("]")
        return raw[1:closing] if closing > 0 else raw
    if raw.count(":") == 1:
        return raw.split(":", 1)[0]
    return raw


def _allowed_web_hosts() -> set[str]:
    hosts = set(LOCAL_WEB_HOSTS)
    configured = str(os.environ.get("GROK_REGISTER_ALLOWED_HOSTS") or "")
    for item in configured.split(","):
        host = _normalize_host(item)
        if host:
            hosts.add(host)
    return hosts

app = FastAPI(title="grok-register WebUI", version="1.2")
# TestClient uses "testserver"; production entrypoints bind to 127.0.0.1.
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=sorted(_allowed_web_hosts()),
    www_redirect=False,
)

_job_lock = threading.Lock()
_job_thread: Optional[threading.Thread] = None
_controller: Any = None
_maintenance_state: Optional[str] = None
_job_state = {
    "running": False,
    "target": 0,
    "success": 0,
    "fail": 0,
    "pending": 0,
    "warnings": 0,
    "uncertain": 0,
    "cancelled": False,
    "started_at": None,
    "finished_at": None,
    "accounts_file": "",
    "error": "",
}

_log_lock = threading.Lock()
_log_seq = 0
_log_instance = uuid.uuid4().hex
_logs = collections.deque(maxlen=LOG_LIMIT)

_database_lock = threading.Lock()
_database_cache = {}
_reauth_manager = None


def _get_database():
    from storage.database import Database
    from storage.legacy_import import import_legacy_directory

    config = _load_config_if_idle()
    path = str(Path(config.get("database_path") or "./data/grok-register.sqlite3").expanduser().resolve())
    with _database_lock:
        database = _database_cache.get(path)
        if database is None or database.file_identity != database.current_file_identity():
            database = Database(path)
            _database_cache[path] = database
        imported = []
        for directory in dict.fromkeys((ROOT, _output_directory())):
            if directory.is_dir():
                imported.extend(import_legacy_directory(database, directory, "", on_error=_append_log))
    for source, summary in imported:
        _append_log(
            "[*] 读取账号列表时导入旧文件: %s | 新增 %s | 重复 %s | 格式错误 %s"
            % (Path(source).name, summary.imported, summary.duplicates, summary.malformed)
        )
    return database


def _database_id(database) -> str:
    path = os.path.normcase(str(Path(database.path).resolve()))
    return hashlib.sha256((path + ":" + database.instance_id).encode("utf-8")).hexdigest()


def _get_account_database(request: Request):
    database = _get_database()
    if request.query_params.get("database_id") != _database_id(database):
        raise HTTPException(status_code=409, detail="账号数据库已变更或未指定，请刷新账号列表")
    return database


def _get_history_database(request: Request):
    # Preserve existing read-only API clients; the WebUI always supplies its list context.
    if "database_id" in request.query_params:
        return _get_account_database(request)
    return _get_database()


def _normalize_date_filter(value: str, end_of_day: bool = False) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        if len(raw) == 10:
            parsed = datetime.datetime.combine(
                datetime.date.fromisoformat(raw),
                datetime.time.max if end_of_day else datetime.time.min,
                tzinfo=datetime.timezone.utc,
            )
        else:
            parsed = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=datetime.timezone.utc)
            parsed = parsed.astimezone(datetime.timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="日期必须使用 ISO 8601 格式") from exc
    return parsed.isoformat(timespec="microseconds")


def _append_log(message: str) -> None:
    global _log_seq
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), str(message))
    with _log_lock:
        _log_seq += 1
        _logs.append({"seq": _log_seq, "line": line})


def _state_snapshot() -> dict[str, Any]:
    with _job_lock:
        snapshot = dict(_job_state)
        snapshot["maintenance"] = _maintenance_state
        return snapshot


def _begin_maintenance(kind: str) -> None:
    global _maintenance_state
    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="注册任务运行期间不能执行维护操作")
        if _maintenance_state is not None:
            raise HTTPException(
                status_code=409,
                detail="已有维护操作正在执行: %s" % _maintenance_state,
            )
        _maintenance_state = str(kind)


def _end_maintenance(kind: str) -> None:
    global _maintenance_state
    with _job_lock:
        if _maintenance_state == str(kind):
            _maintenance_state = None


def _load_config_if_idle() -> dict[str, Any]:
    with _job_lock:
        if not _job_state["running"] and _maintenance_state is None:
            engine.load_config()
        return dict(engine.config)


def _output_directory() -> Path:
    configured = str(os.environ.get("GROK_REGISTER_OUTPUT_DIR") or "").strip()
    return Path(configured).expanduser().resolve() if configured else ROOT


def _new_accounts_file() -> str:
    directory = _output_directory()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return str(directory / ("accounts_%s.txt" % stamp))


def _update_progress(batch: Any) -> None:
    with _job_lock:
        _job_state["success"] = int(batch.success_count)
        _job_state["fail"] = int(batch.fail_count)
        _job_state["pending"] = int(batch.registered_unsaved_count)
        _job_state["warnings"] = int(batch.postprocess_warning_count)
        _job_state["uncertain"] = int(getattr(batch, "uncertain_count", 0) or 0)
        _job_state["cancelled"] = bool(batch.cancelled)


def _run_job(count: int, controller: Any, accounts_file: str) -> None:
    global _controller
    try:
        batch = engine.run_registration_common(
            count=count,
            log_callback=_append_log,
            cancel_callback=controller.should_stop,
            accounts_output_file=accounts_file,
            observer=lambda batch, _account, _output: _update_progress(batch),
        )
        _update_progress(batch)
    except Exception as exc:
        with _job_lock:
            _job_state["error"] = str(exc)
        _append_log("[!] WebUI 任务异常: %s" % exc)
    finally:
        with _job_lock:
            _job_state["running"] = False
            _job_state["finished_at"] = time.time()
            _job_state["cancelled"] = bool(
                _job_state["cancelled"] or controller.should_stop()
            )
            _controller = None
        _append_log("[*] WebUI 任务结束")


@app.get("/", include_in_schema=False)
def index():
    react_index = FRONTEND_DIST / "index.html"
    if react_index.is_file():
        return FileResponse(react_index, headers={"Cache-Control": "no-store"})

    return PlainTextResponse(
        "WebUI 尚未构建 / WebUI has not been built.\n"
        "请在项目根目录执行 / Run from the project root:\n\n"
        "cd frontend\n"
        "npm install\n"
        "npm run build\n\n"
        "完成后刷新页面 / Refresh this page after the build.\n",
        status_code=503,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/favicon.svg", include_in_schema=False)
@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    icon = FRONTEND_DIST / "favicon.svg"
    if not icon.is_file():
        raise HTTPException(status_code=404, detail="资源不存在")
    return FileResponse(
        icon, media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/assets/{asset_name}", include_in_schema=False)
def frontend_asset(asset_name: str):
    if Path(asset_name).name != asset_name:
        raise HTTPException(status_code=404, detail="资源不存在")
    asset = FRONTEND_ASSETS / asset_name
    if not asset.is_file():
        raise HTTPException(status_code=404, detail="资源不存在")
    return FileResponse(
        asset,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@app.middleware("http")
async def protect_outlook_mailbox_api(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/mailboxes/outlook"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.middleware("http")
async def require_web_auth(request: Request, call_next):
    settings = web_auth.load_settings()
    try:
        web_auth.validate_settings(settings)
        if any("*" in host for host in _allowed_web_hosts()):
            raise web_auth.AuthConfigurationError("WebUI allowed hosts must be explicit")
        if _allowed_web_hosts() - LOCAL_WEB_HOSTS and not settings.enabled:
            raise web_auth.AuthConfigurationError("Remote WebUI hosts require WebUI authentication")
    except web_auth.AuthConfigurationError as exc:
        return JSONResponse(
            {"detail": str(exc)},
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )

    if not settings.enabled:
        return await call_next(request)

    path = request.url.path
    public_paths = {
        "/health",
        "/api/auth/status",
        "/api/auth/login",
        "/api/auth/logout",
        "/",
        "/favicon.svg",
        "/favicon.ico",
    }
    if path in public_paths or path.startswith("/assets/"):
        return await call_next(request)

    if web_auth.read_session(request, settings) is None:
        return JSONResponse(
            {"detail": "需要登录 WebUI"},
            status_code=401,
            headers={
                "Cache-Control": "no-store",
                "WWW-Authenticate": "Session",
            },
        )

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        try:
            _require_local_origin(request)
        except HTTPException as exc:
            return JSONResponse(
                {"detail": exc.detail},
                status_code=exc.status_code,
                headers={"Cache-Control": "no-store"},
            )
    return await call_next(request)


def _require_local_origin(request: Request) -> None:
    origin = str(request.headers.get("origin") or "").strip()
    site = str(request.headers.get("sec-fetch-site") or "").lower()
    if site and site not in {"none", "same-origin"}:
        raise HTTPException(status_code=403, detail="仅允许同源 WebUI 请求")
    if origin and (
        request.url.hostname not in _allowed_web_hosts()
        or origin != "%s://%s" % (request.url.scheme, request.url.netloc)
    ):
        raise HTTPException(status_code=403, detail="仅允许同源 WebUI 请求")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/auth/status")
def auth_status(request: Request):
    settings = web_auth.load_settings()
    try:
        web_auth.validate_settings(settings)
    except web_auth.AuthConfigurationError as exc:
        return JSONResponse(
            {"detail": str(exc)},
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    username = web_auth.read_session(request, settings)
    return JSONResponse(
        {
            "ok": True,
            "enabled": settings.enabled,
            "authenticated": (not settings.enabled) or bool(username),
            "username": username or (settings.username if not settings.enabled else None),
        },
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/auth/login")
async def auth_login(request: Request):
    _require_local_origin(request)
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="登录请求必须是 JSON 对象") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="登录请求必须是 JSON 对象")
    username = payload.get("username")
    password = payload.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        raise HTTPException(status_code=400, detail="用户名和密码不能为空")

    settings = web_auth.load_settings()
    try:
        web_auth.validate_settings(settings)
    except web_auth.AuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not settings.enabled:
        raise HTTPException(status_code=400, detail="WebUI 鉴权未启用")
    if not web_auth.authenticate(settings, username, password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    response = JSONResponse(
        {
            "ok": True,
            "enabled": True,
            "authenticated": True,
            "username": settings.username,
        },
        headers={"Cache-Control": "no-store"},
    )
    web_auth.revoke_session(request)
    web_auth.set_session_cookie(response, request, web_auth.issue_session(settings), settings)
    return response


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    _require_local_origin(request)
    settings = web_auth.load_settings()
    response = JSONResponse(
        {
            "ok": True,
            "enabled": settings.enabled,
            "authenticated": not settings.enabled,
            "username": None,
        },
        headers={"Cache-Control": "no-store"},
    )
    web_auth.revoke_session(request)
    web_auth.clear_session_cookie(response, request)
    return response


@app.post("/api/health-check")
async def dependency_health_check(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    if not isinstance(payload, dict) or type(payload.get("connectivity", False)) is not bool:
        raise HTTPException(status_code=400, detail="connectivity 必须是布尔值")

    kind = "dependency_health_check"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        cfg = engine.validate_config_structure(dict(engine.config))
        from preflight import run_health_checks
        result = await run_in_threadpool(
            run_health_checks, cfg, payload.get("connectivity", False), _append_log
        )
    except (engine.ConfigError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)

    _append_log(
        "[*] 依赖健康检查完成: Result: %s | errors=%s warnings=%s"
        % (result["result"], result["error_count"], result["warning_count"])
    )
    return JSONResponse(content=result, headers={"Cache-Control": "no-store"})


@app.get("/api/config")
def get_config():
    return {"ok": True, "config": _load_config_if_idle()}


@app.get("/api/adspower/diagnostics")
def adspower_diagnostics(request: Request):
    _require_local_origin(request)
    cfg = _load_config_if_idle()
    if not cfg.get("adspower_enabled"):
        result = {"status": "disabled", "cli_present": None, "credentials_present": None}
    else:
        from adspower_diagnostics import inspect_local_prerequisites

        result = inspect_local_prerequisites()
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


def _require_local_installer(request: Request, write=False) -> None:
    """Installation is never available through a public/reverse-proxied WebUI."""
    _require_local_origin(request)
    if (request.url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or request.client is None
            or request.client.host not in {"127.0.0.1", "::1"}):
        raise HTTPException(status_code=403, detail="只能通过服务器本机 WebUI 安装")
    if write and request.headers.get("origin") != (
            f"{request.url.scheme}://{request.url.netloc}"):
        raise HTTPException(status_code=403, detail="安装必须由同源页面确认")


@app.get("/api/adspower/install-preview")
def adspower_install_preview(request: Request):
    _require_local_installer(request)
    if not _load_config_if_idle().get("adspower_enabled"):
        raise HTTPException(status_code=409, detail="AdsPower CLI 功能未启用")
    from adspower_installer import InstallError, preview_latest

    try:
        result = preview_latest()
    except InstallError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/install")
async def adspower_install(request: Request):
    _require_local_installer(request, write=True)
    body = await request.json()
    if not isinstance(body, dict) or body.get("confirm") is not True or type(body.get("version")) is not str:
        raise HTTPException(status_code=400, detail="需要确认安装的官方最新版本")
    if not _load_config_if_idle().get("adspower_enabled"):
        raise HTTPException(status_code=409, detail="AdsPower CLI 功能未启用")
    from adspower_installer import InstallError, install_confirmed

    try:
        result = await run_in_threadpool(install_confirmed, body["version"])
    except InstallError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


def _require_adspower_enabled(request: Request):
    _require_local_installer(request)
    cfg = _load_config_if_idle()
    if not cfg.get("adspower_enabled"):
        raise HTTPException(status_code=409, detail="AdsPower CLI 功能未启用")
    return cfg


@app.get("/api/adspower/cli-status")
async def adspower_cli_status(request: Request):
    _require_adspower_enabled(request)
    from adspower_runtime_process import ProcessError, status

    try:
        result = await run_in_threadpool(status)
    except ProcessError as exc:
        result = {"status": exc.status}
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/cli-lifecycle")
async def adspower_cli_lifecycle(request: Request):
    _require_local_installer(request, write=True)
    cfg = _load_config_if_idle()
    if not cfg.get("adspower_enabled"):
        raise HTTPException(status_code=409, detail="AdsPower CLI 功能未启用")
    body = await request.json()
    if not isinstance(body, dict) or body.get("confirm") is not True or body.get("action") not in {"start", "stop"}:
        raise HTTPException(status_code=400, detail="必须明确确认启动或停止独立 CLI")
    from adspower_runtime_process import ProcessError, start_confirmed, stop_confirmed

    try:
        result = await run_in_threadpool(start_confirmed if body["action"] == "start" else stop_confirmed)
    except ProcessError as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/kernel")
async def adspower_install_kernel(request: Request):
    _require_local_installer(request, write=True)
    cfg = _load_config_if_idle()
    if (not cfg.get("adspower_enabled")
            or not (cfg.get("adspower_managed_cli_owned_page")
                    or cfg.get("adspower_managed_cli_sessions")
                    or cfg.get("adspower_managed_cli_registration"))):
        raise HTTPException(status_code=409, detail="浏览器管理或自有页面测试未启用")
    payload = await request.json()
    if (not isinstance(payload, dict)
            or payload.get("confirm") is not True
            or type(payload.get("version")) is not str
            or not payload["version"]
            or payload["version"] != cfg.get("adspower_kernel_version")):
        raise HTTPException(status_code=400, detail="必须使用已保存版本并手动确认内核安装")
    from adspower_runtime_process import ProcessError, install_chrome_kernel_confirmed

    try:
        result = await run_in_threadpool(install_chrome_kernel_confirmed, payload["version"])
    except ProcessError as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/adspower/runtime-status")
async def adspower_runtime_status(request: Request):
    _require_adspower_enabled(request)
    from adspower_runtime import AdsPowerLocalApi, RuntimeErrorLocal

    try:
        result = await run_in_threadpool(lambda: AdsPowerLocalApi().status())
    except RuntimeErrorLocal as exc:
        result = {"status": exc.status, "authenticated": None,
                  "profile_permission": "not_checked"}
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/adspower/profiles")
async def adspower_profiles(request: Request, page: int = Query(default=1, ge=1, le=1000)):
    cfg = _require_adspower_enabled(request)
    from adspower_runtime import AdsPowerLocalApi, RuntimeErrorLocal, selected_profile_ids
    from adspower_runtime_process import ProcessError, profiles_via_managed_cli

    try:
        if cfg.get("adspower_managed_cli_readonly"):
            result = await run_in_threadpool(profiles_via_managed_cli, page)
        else:
            result = await run_in_threadpool(lambda: AdsPowerLocalApi().profiles(page))
    except (RuntimeErrorLocal, ProcessError) as exc:
        raise HTTPException(status_code=503, detail=exc.status) from exc
    result["selected"] = selected_profile_ids(cfg)
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/adspower/sessions")
async def adspower_sessions_list(request: Request):
    cfg = _require_adspower_enabled(request)
    from adspower_runtime_process import ProcessError
    from adspower_sessions import SessionError, list_managed_sessions
    try:
        result = await run_in_threadpool(list_managed_sessions, cfg)
    except (SessionError, ProcessError) as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/sessions")
async def adspower_sessions_action(request: Request):
    _require_local_installer(request, write=True)
    cfg = _load_config_if_idle()
    payload = await request.json()
    if (not isinstance(payload, dict) or payload.get("confirm") is not True
            or payload.get("action") not in ("start", "stop")
            or type(payload.get("profile_id")) is not str):
        raise HTTPException(status_code=400, detail="必须确认要启动或关闭的已有浏览器环境")
    from adspower_runtime_process import ProcessError
    from adspower_sessions import SessionError, start_managed_profile, stop_managed_profile
    try:
        handler = start_managed_profile if payload["action"] == "start" else stop_managed_profile
        result = await run_in_threadpool(handler, payload["profile_id"], cfg)
    except (SessionError, ProcessError) as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/smoke")
async def adspower_smoke(request: Request):
    _require_local_installer(request, write=True)
    cfg = _load_config_if_idle()
    if not cfg.get("adspower_enabled"):
        raise HTTPException(status_code=409, detail="AdsPower CLI 功能未启用")
    payload = await request.json()
    if not isinstance(payload, dict) or payload.get("confirm") is not True or type(payload.get("profile_id")) is not str:
        raise HTTPException(status_code=400, detail="必须手动确认所选环境的自有页面测试")
    from adspower_runtime import RuntimeErrorLocal, smoke_owned_page
    from adspower_runtime_process import ProcessError, smoke_owned_page_via_managed_cli

    try:
        if cfg.get("adspower_managed_cli_owned_page"):
            result = await run_in_threadpool(
                smoke_owned_page_via_managed_cli, payload["profile_id"], cfg
            )
        else:
            result = await run_in_threadpool(smoke_owned_page, payload["profile_id"], cfg)
    except (RuntimeErrorLocal, ProcessError) as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.post("/api/adspower/sandbox-signup")
async def adspower_sandbox_signup(request: Request):
    """Explicit single-profile E2E against this process's loopback-only fixture."""
    _require_local_installer(request, write=True)
    cfg = _load_config_if_idle()
    if not cfg.get("adspower_enabled") or not cfg.get("adspower_managed_cli_owned_page"):
        raise HTTPException(status_code=409, detail="请先启用单环境自有页面测试")
    payload = await request.json()
    if (not isinstance(payload, dict) or payload.get("confirm") is not True
            or type(payload.get("profile_id")) is not str):
        raise HTTPException(status_code=400, detail="必须手动确认一个已保存的环境")
    from adspower_runtime import selected_profile_ids
    from adspower_runtime_process import ProcessError
    from owned_signup_e2e import SandboxFlowError, run_owned_signup

    if payload["profile_id"] not in selected_profile_ids(cfg):
        raise HTTPException(status_code=409, detail="未选择或未保存此环境")
    try:
        result = await run_in_threadpool(
            run_owned_signup, "adspower", profile_id=payload["profile_id"], config=cfg
        )
    except ProcessError as exc:
        raise HTTPException(status_code=409, detail=exc.status) from exc
    except SandboxFlowError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.put("/api/config")
async def put_config(request: Request):
    _require_local_origin(request)
    updates = await request.json()
    if not isinstance(updates, dict):
        raise HTTPException(status_code=400, detail="配置更新必须是 JSON 对象")

    allowed = set(engine.DEFAULT_CONFIG)
    unknown = sorted(set(updates) - allowed)
    if unknown:
        raise HTTPException(status_code=400, detail="未知配置项: " + ", ".join(unknown))

    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="任务运行期间不能修改配置")
        if _maintenance_state is not None:
            raise HTTPException(status_code=409, detail="维护操作期间不能修改配置")
        engine.load_config()
        previous = dict(engine.config)
        candidate = {**previous, **updates}
        try:
            validated = engine.validate_config_structure(candidate)
        except engine.ConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        engine.config.clear()
        engine.config.update(validated)
        try:
            engine.save_config()
        except engine.ConfigError as exc:
            engine.config.clear()
            engine.config.update(previous)
            raise HTTPException(status_code=500, detail="配置保存失败") from exc
        result = dict(engine.config)
    return {"ok": True, "config": result}


@app.get("/api/mailboxes/outlook")
def get_outlook_mailboxes(request: Request):
    _require_local_origin(request)
    from outlook_mailbox_pool import load_outlook_mailbox_editor
    cfg = _load_config_if_idle()
    try:
        summary = load_outlook_mailbox_editor(cfg.get("outlook_accounts_file", ""))
    except OSError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return JSONResponse({"ok": True, **summary})


@app.put("/api/mailboxes/outlook")
async def put_outlook_mailboxes(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), str):
        raise HTTPException(status_code=400, detail="请求必须包含字符串字段 data")
    from outlook_mailbox_pool import (
        MailboxEditConflict, mailbox_file_version, resolve_mailbox_path, save_outlook_mailbox_pool,
    )
    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="任务运行期间不能修改 Outlook 邮箱池")
        if _maintenance_state is not None:
            raise HTTPException(status_code=409, detail="维护操作期间不能修改 Outlook 邮箱池")
        engine.load_config()
        previous = dict(engine.config)
        source = previous.get("outlook_accounts_file", "")
        path = payload.get("path", source)
        version = payload.get("version")
        try:
            if not isinstance(version, str) or version != mailbox_file_version(source):
                raise MailboxEditConflict("邮箱池或配置路径已变更，请重新加载后再保存")
            candidate = engine.validate_config_structure({
                **previous, "outlook_accounts_file": path,
            })
            target = candidate["outlook_accounts_file"]
            if resolve_mailbox_path(target) == resolve_mailbox_path(source):
                summary = save_outlook_mailbox_pool(target, payload["data"], expected_version=version)
            else:
                def commit_path():
                    engine.config.clear()
                    engine.config.update(candidate)
                    try:
                        engine.save_config()
                    except Exception:
                        engine.config.clear()
                        engine.config.update(previous)
                        raise

                summary = save_outlook_mailbox_pool(target, payload["data"], commit_new_path=commit_path)
        except MailboxEditConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (ValueError, RuntimeError, OSError, engine.ConfigError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    _append_log("[*] Outlook 邮箱池已保存: %s 个账号" % summary["count"])
    return JSONResponse({"ok": True, **summary})


@app.post("/api/mailboxes/outlook/test")
async def test_outlook_mailboxes(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), str):
        raise HTTPException(status_code=400, detail="请求必须包含字符串字段 data")
    from outlook_mailbox_pool import probe_outlook_mailbox_pool_data

    kind = "outlook_mailbox_test"
    _begin_maintenance(kind)
    try:
        try:
            summary = await run_in_threadpool(probe_outlook_mailbox_pool_data, payload["data"])
        except (ValueError, RuntimeError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log(
        "[*] Outlook 邮箱池健康检查完成: %s/%s 个账号可用"
        % (summary["healthy"], summary["count"])
    )
    return JSONResponse({"ok": True, **summary})


@app.get("/api/proxy-pool/status")
def proxy_pool_status():
    from proxy_pool import manager_snapshot
    cfg = _load_config_if_idle()
    return {"ok": True, **manager_snapshot(config=cfg)}


@app.post("/api/proxy-pool/reload")
def proxy_pool_reload(request: Request):
    _require_local_origin(request)
    from proxy_pool import get_manager
    kind = "proxy_reload"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            manager = get_manager(config=cfg, log=_append_log)
            snapshot = manager.reload_sources(force=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理池已重新加载")
    return {"ok": True, **snapshot}


@app.post("/api/proxy-pool/test")
def proxy_pool_test(request: Request):
    _require_local_origin(request)
    from proxy_pool import get_manager
    kind = "proxy_test"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            manager = get_manager(config=cfg, log=_append_log)
            manager.reload_sources(force=True)
            results = manager.probe_all(force=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理池测试完成: %s 个节点" % len(results))
    return {"ok": True, "results": results, **manager.snapshot()}


@app.post("/api/proxy-pool/preflight")
def proxy_pool_preflight(request: Request, node_id: str = Query(..., min_length=1)):
    _require_local_origin(request)
    from proxy_pool import get_manager
    kind = "proxy_preflight"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            if not cfg.get("proxy_pool_preflight_enabled", True):
                raise HTTPException(status_code=409, detail="注册路径预检已在配置中关闭")
            manager = get_manager(config=cfg, log=_append_log)
            result = manager.preflight_node(node_id)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理节点注册路径预检完成: %s" % node_id)
    return {"ok": True, "result": result, **manager.snapshot()}


@app.get("/api/status")
def status():
    return {"ok": True, **_state_snapshot()}


@app.get("/api/logs")
def logs(after: int = Query(default=0, ge=0), instance: str = ""):
    with _log_lock:
        if instance and instance != _log_instance:
            after = 0
        entries = [dict(item) for item in _logs if int(item["seq"]) > after]
        latest = int(_log_seq)
    return {"ok": True, "instance": _log_instance, "latest": latest, "entries": entries}


@app.get("/api/accounts")
def list_accounts(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: str = Query(default=""),
    registration_status: str = Query(default=""),
    authorization_status: str = Query(default=""),
    email_provider: str = Query(default=""),
    registration_run_id: Optional[int] = Query(default=None, ge=1),
    date_from: str = Query(default=""),
    date_to: str = Query(default=""),
    cpa_status: str = Query(default=""),
    grok2api_local_status: str = Query(default=""),
    grok2api_remote_status: str = Query(default=""),
):
    _require_local_origin(request)
    database = _get_database()
    result = database.list_accounts(
        limit=limit,
        offset=offset,
        search=search,
        registration_status=registration_status,
        authorization_status=authorization_status,
        email_provider=email_provider,
        registration_run_id=registration_run_id,
        date_from=_normalize_date_filter(date_from),
        date_to=_normalize_date_filter(date_to, end_of_day=True),
        cpa_status=cpa_status,
        grok2api_local_status=grok2api_local_status,
        grok2api_remote_status=grok2api_remote_status,
    )
    return JSONResponse(
        content={"ok": True, **result, "limit": limit, "offset": offset, "database_id": _database_id(database)},
        headers={"Cache-Control": "no-store"},
    )


def _delete_accounts(request: Request, account_ids: list[int]) -> int:
    kind = "account_delete"
    _begin_maintenance(kind)
    try:
        with _job_lock:
            engine.load_config()
        return _get_account_database(request).delete_accounts(account_ids)
    finally:
        _end_maintenance(kind)


@app.delete("/api/accounts")
async def delete_accounts(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    account_ids = payload.get("ids") if isinstance(payload, dict) else None
    if not isinstance(account_ids, list) or not account_ids:
        raise HTTPException(status_code=400, detail="请提供非空账号 ID 列表")
    if any(type(value) is not int or value < 1 for value in account_ids):
        raise HTTPException(status_code=400, detail="账号 ID 必须是正整数")
    deleted = await run_in_threadpool(_delete_accounts, request, account_ids)
    return {"ok": True, "deleted_count": deleted, "legacy_files_unchanged": True}


@app.get("/api/accounts/{account_id}")
def get_account(account_id: int, request: Request):
    _require_local_origin(request)
    account = _get_account_database(request).get_account(account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="账号不存在")
    return JSONResponse(
        content={"ok": True, "account": account},
        headers={"Cache-Control": "no-store"},
    )


@app.delete("/api/accounts/{account_id}")
def delete_account(account_id: int, request: Request):
    _require_local_origin(request)
    if not _delete_accounts(request, [account_id]):
        raise HTTPException(status_code=404, detail="账号不存在")
    return {"ok": True, "deleted": True, "legacy_files_unchanged": True}


@app.post("/api/accounts/export")
async def export_accounts(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    account_ids = payload.get("ids") if isinstance(payload, dict) else None
    if not isinstance(account_ids, list) or not account_ids:
        raise HTTPException(status_code=400, detail="请提供非空账号 ID 列表")
    if any(type(value) is not int or value < 1 for value in account_ids):
        raise HTTPException(status_code=400, detail="账号 ID 必须是正整数")
    ids = account_ids
    unique_ids = list(dict.fromkeys(ids))
    rows = _get_account_database(request).export_accounts(unique_ids)
    if len(rows) != len(unique_ids):
        raise HTTPException(status_code=404, detail="部分账号不存在")
    body = "".join(
        "%s----%s----%s\n" % (row["email"], row["password"], row["sso"])
        for row in rows
    )
    return Response(
        content=body,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="accounts-export.txt"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/stats")
def account_stats(request: Request):
    _require_local_origin(request)
    database = _get_history_database(request)
    return JSONResponse(
        content={"ok": True, **database.account_stats(), "database_id": _database_id(database)},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/jobs/history")
def registration_history(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    _require_local_origin(request)
    database = _get_database()
    return JSONResponse(
        content={
            "ok": True, **database.list_registration_runs(limit, offset), "database_id": _database_id(database),
            "limit": limit, "offset": offset,
        },
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/jobs/history/{run_id}/attempts")
def registration_attempt_history(
    run_id: int,
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    _require_local_origin(request)
    result = _get_history_database(request).list_registration_attempts(run_id, limit, offset)
    if result is None:
        raise HTTPException(status_code=404, detail="注册批次不存在")
    return JSONResponse(
        content={"ok": True, **result, "limit": limit, "offset": offset},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/jobs/history/{run_id}/attempts/{attempt_id}/screenshot")
def registration_attempt_screenshot(run_id: int, attempt_id: int, request: Request):
    _require_local_origin(request)
    database = _get_history_database(request)
    attempt = database.get_registration_attempt(run_id, attempt_id)
    if attempt is None or not attempt["screenshot_path"]:
        raise HTTPException(status_code=404, detail="失败截图不存在")

    diagnostics_dir = (
        Path(database.path).expanduser().resolve().parent / "diagnostics" / "registration"
    )
    screenshot = Path(attempt["screenshot_path"]).resolve()
    try:
        screenshot.relative_to(diagnostics_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=404, detail="失败截图不存在")
    if not screenshot.is_file():
        raise HTTPException(status_code=404, detail="失败截图不存在")
    return FileResponse(
        screenshot,
        media_type="image/png",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.post("/api/reauth/start")
async def start_reauthentication(request: Request):
    _require_local_origin(request)
    payload = await request.json()
    ids = payload.get("ids") if isinstance(payload, dict) else None
    if not isinstance(ids, list) or not ids or len(ids) > 200:
        raise HTTPException(status_code=400, detail="请选择 1-200 个账号")
    if any(type(value) is not int or value < 1 for value in ids):
        raise HTTPException(status_code=400, detail="账号 ID 必须是正整数")

    global _reauth_manager
    kind = "account_reauthentication"
    _begin_maintenance(kind)
    try:
        with _job_lock:
            engine.load_config()
        from reauth_jobs import ReauthManager, browser_login, refresh_integrations

        manager = ReauthManager(
            _get_account_database(request), browser_login, refresh_integrations,
            _output_directory(), log=_append_log, on_finish=lambda: _end_maintenance(kind),
        )
        job_id = manager.start(ids)
        _reauth_manager = manager
        return {"ok": True, "job_id": job_id}
    except (ValueError, LookupError, engine.ConfigError) as exc:
        _end_maintenance(kind)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        _end_maintenance(kind)
        raise


@app.get("/api/reauth/status")
def reauthentication_status(request: Request):
    _require_local_origin(request)
    manager = _reauth_manager
    return JSONResponse(
        content={"ok": True, **(manager.status() if manager else {"running": False, "job": None})},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/reauth/stop")
def stop_reauthentication(request: Request):
    _require_local_origin(request)
    manager = _reauth_manager
    return {"ok": True, "stopped": manager.stop() if manager else False}


@app.get("/api/reauth/history")
def reauthentication_history(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    _require_local_origin(request)
    database = _get_database()
    return JSONResponse(
        content={"ok": True, **database.list_jobs("reauthentication", limit, offset), "database_id": _database_id(database)},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/reauth/jobs/{job_id}")
def reauthentication_job(job_id: int, request: Request):
    _require_local_origin(request)
    job = _get_history_database(request).get_job(job_id)
    if job is None or job["job_type"] != "reauthentication":
        raise HTTPException(status_code=404, detail="重新登录任务不存在")
    return JSONResponse(content={"ok": True, "job": job}, headers={"Cache-Control": "no-store"})


@app.post("/api/start")
def start(request: Request):
    _require_local_origin(request)
    global _job_thread, _controller

    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="已有注册任务正在运行")
        if _maintenance_state is not None:
            raise HTTPException(status_code=409, detail="维护操作进行中，暂不能启动注册: %s" % _maintenance_state)

        engine.load_config()
        try:
            validated = engine.validate_run_requirements(dict(engine.config))
        except engine.ConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            from adspower_registration import RegistrationProfileError, validate_runtime
            validate_runtime(validated)
        except RegistrationProfileError as exc:
            raise HTTPException(status_code=400, detail=exc.status) from exc
        engine.config.clear()
        engine.config.update(validated)

        count = engine.resolve_registration_count(
            int(engine.config["register_count"]), log_callback=_append_log
        )
        controller = engine.CliStopController()
        accounts_file = _new_accounts_file()

        _job_state.update({
            "running": True,
            "target": count,
            "success": 0,
            "fail": 0,
            "pending": 0,
            "warnings": 0,
            "uncertain": 0,
            "cancelled": False,
            "started_at": time.time(),
            "finished_at": None,
            "accounts_file": accounts_file,
            "error": "",
        })
        _controller = controller
        thread = threading.Thread(
            target=_run_job,
            args=(count, controller, accounts_file),
            name="grok-register-web-job",
            daemon=True,
        )
        _job_thread = thread
        try:
            thread.start()
        except Exception:
            _job_state["running"] = False
            _job_state["finished_at"] = time.time()
            _controller = None
            _job_thread = None
            raise

    _append_log("[*] WebUI 启动注册任务，目标数量: %s" % count)
    return {"ok": True, "started": True, "target": count, "accounts_file": accounts_file}


@app.post("/api/stop")
def stop(request: Request):
    _require_local_origin(request)
    with _job_lock:
        controller = _controller
        running = bool(_job_state["running"])
    if not running or controller is None:
        return {"ok": True, "stopped": False}
    controller.stop()
    _append_log("[!] WebUI 已发送停止请求")
    return {"ok": True, "stopped": True}


def main() -> None:
    import uvicorn

    uvicorn.run("web.server:app", host="127.0.0.1", port=8092, workers=1)


if __name__ == "__main__":
    main()
