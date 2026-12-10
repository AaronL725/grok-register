"""Optional single-admin authentication for the local WebUI control plane."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Request
from fastapi.responses import Response

COOKIE_NAME = "grok_register_session"
SESSION_VERSION = 2
DEFAULT_TTL_SECONDS = 12 * 60 * 60
MIN_TTL_SECONDS = 5 * 60
MAX_TTL_SECONDS = 7 * 24 * 60 * 60

# The WebUI runs in one process; sessions deliberately expire on restart.
_sessions: dict[str, int] = {}
_session_lock = threading.Lock()


class AuthConfigurationError(RuntimeError):
    """Raised when authentication is enabled with an unsafe configuration."""


@dataclass(frozen=True)
class AuthSettings:
    enabled: bool
    username: str
    password: str
    session_secret: str
    ttl_seconds: int


def _env(name: str, default: str = "") -> str:
    return str(os.environ.get(name, default) or "")


def _ttl_seconds() -> int:
    raw = _env("GROK_REGISTER_SESSION_TTL_SECONDS", str(DEFAULT_TTL_SECONDS)).strip()
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = DEFAULT_TTL_SECONDS
    return max(MIN_TTL_SECONDS, min(MAX_TTL_SECONDS, value))


def load_settings() -> AuthSettings:
    password = _env("GROK_REGISTER_AUTH_PASSWORD")
    return AuthSettings(
        enabled=bool(password),
        username=_env("GROK_REGISTER_AUTH_USERNAME", "admin").strip() or "admin",
        password=password,
        session_secret=_env("GROK_REGISTER_SESSION_SECRET"),
        ttl_seconds=_ttl_seconds(),
    )


def validate_settings(settings: Optional[AuthSettings] = None) -> AuthSettings:
    settings = settings or load_settings()
    if not settings.enabled:
        return settings
    if not settings.session_secret:
        raise AuthConfigurationError("GROK_REGISTER_SESSION_SECRET is required when WebUI auth is enabled")
    if len(settings.session_secret.encode("utf-8")) < 16:
        raise AuthConfigurationError("GROK_REGISTER_SESSION_SECRET must be at least 16 bytes")
    return settings


def authenticate(settings: AuthSettings, username: str, password: str) -> bool:
    user_ok = hmac.compare_digest(
        str(username or "").encode("utf-8"),
        settings.username.encode("utf-8"),
    )
    password_ok = hmac.compare_digest(
        str(password or "").encode("utf-8"),
        settings.password.encode("utf-8"),
    )
    return user_ok and password_ok


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def _sign(settings: AuthSettings, payload: bytes) -> bytes:
    key = hmac.digest(settings.session_secret.encode("utf-8"),
                      b"webui-session\x00" + settings.password.encode("utf-8"), "sha256")
    return hmac.digest(key, payload, "sha256")


def issue_session(settings: AuthSettings, now: Optional[float] = None) -> str:
    validate_settings(settings)
    issued_at = int(time.time() if now is None else now)
    expires_at = issued_at + settings.ttl_seconds
    payload = json.dumps({
        "v": SESSION_VERSION,
        "sub": settings.username,
        "iat": issued_at,
        "exp": expires_at,
        "nonce": secrets.token_urlsafe(24),
    }, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("utf-8")
    token = _b64encode(payload) + "." + _b64encode(_sign(settings, payload))
    with _session_lock:
        for expired in [key for key, exp in _sessions.items() if exp <= issued_at]:
            del _sessions[expired]
        _sessions[token] = expires_at
    return token


def verify_session(settings: AuthSettings, token: str, now: Optional[float] = None) -> Optional[str]:
    if not settings.enabled or not token or "." not in token:
        return None
    current_time = int(time.time() if now is None else now)
    with _session_lock:
        if _sessions.get(token, 0) <= current_time:
            _sessions.pop(token, None)
            return None
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        payload = _b64decode(encoded_payload)
        if not hmac.compare_digest(encoded_signature, _b64encode(_sign(settings, payload))):
            return None
        data = json.loads(payload.decode("utf-8"))
        if data.get("v") != SESSION_VERSION:
            return None
        if data.get("sub") != settings.username:
            return None
        expires_at = int(data.get("exp", 0))
        if expires_at <= current_time:
            return None
        return str(data["sub"])
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def revoke_session(request: Request) -> None:
    with _session_lock:
        _sessions.pop(request.cookies.get(COOKIE_NAME, ""), None)


def read_session(request: Request, settings: Optional[AuthSettings] = None) -> Optional[str]:
    settings = settings or load_settings()
    return verify_session(settings, str(request.cookies.get(COOKIE_NAME) or ""))


def set_session_cookie(response: Response, request: Request, token: str, settings: AuthSettings) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.ttl_seconds,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/",
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
