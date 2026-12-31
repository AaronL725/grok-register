# WebUI authentication

[Project home](../README.en.md) · [简体中文](webui-auth.md)

The WebUI remains local-only by default and does not require a login. Enable single-admin authentication when the WebUI is placed behind a reverse proxy for controlled remote access.

## Enabling authentication

Set the following environment variables and restart the service:

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_SESSION_TTL_SECONDS=43200
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
```

Leaving `GROK_REGISTER_AUTH_PASSWORD` empty preserves local no-auth mode. Configuring a non-local Host requires authentication; otherwise the service returns 503. When enabled, all WebUI APIs require a valid session except health, the login page and its static assets, authentication status, login and logout.

## Settings

| Variable | Description |
| --- | --- |
| `GROK_REGISTER_AUTH_USERNAME` | Admin username; defaults to `admin` |
| `GROK_REGISTER_AUTH_PASSWORD` | Login password; setting it enables authentication |
| `GROK_REGISTER_SESSION_SECRET` | Session-signing secret; required when authentication is enabled and must be at least 16 bytes |
| `GROK_REGISTER_SESSION_TTL_SECONDS` | Session lifetime in seconds; defaults to `43200` and is clamped to 5 minutes through 7 days |
| `GROK_REGISTER_ALLOWED_HOSTS` | Comma-separated allowed Host values for the reverse proxy; use hostnames or IPs without a scheme |

## Reverse-proxy requirements

- Terminate HTTPS at the reverse proxy. Never expose `127.0.0.1:8092` directly.
- Preserve the client `Host` header and set `X-Forwarded-Proto: https`.
- Trust forwarded headers only from explicitly identified local reverse proxies; do not use a wildcard. Compose defaults to 127.0.0.1; other trusted proxy sources require explicit administrator configuration via `GROK_REGISTER_FORWARDED_ALLOW_IPS`.
- Add request rate limiting and access logging at the reverse proxy; the application does not provide distributed login throttling.

## Sessions and CSRF

- Sessions are signed with HMAC-SHA256 and require no additional Python package.
- Cookies are `HttpOnly` and `SameSite=Strict`, and become `Secure` on HTTPS requests.
- State-changing requests still pass the same-origin Origin check.
- Changing the password or `GROK_REGISTER_SESSION_SECRET` invalidates existing sessions. Signing out revokes the current session on the server.
- Sessions are held in single-process memory and require a new login after restart. Multiple Uvicorn workers or replicas sharing sessions are not supported.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/auth/status` | Returns whether authentication is enabled and the current session state |
| `POST` | `/api/auth/login` | Signs in with JSON `{"username":"...","password":"..."}` |
| `POST` | `/api/auth/logout` | Clears the current session |

## Verify the deployment

1. Open the home page in a fresh browser session. With authentication enabled, expect the login page. A successful `/health` response cannot verify authentication.
2. Sign in and check that settings load. For HTTP 403, compare the browser URL with the forwarded host and scheme.
3. Sign out and refresh. Restarting the server also invalidates existing sessions.

Compose reads the variables above. After changing them, run `docker compose up -d` from the repository root. See [Docker deployment](docker.en.md). Keep passwords, session secrets and internal hostnames out of version control.
