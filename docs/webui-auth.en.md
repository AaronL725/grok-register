# WebUI authentication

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

Authentication is disabled when `GROK_REGISTER_AUTH_PASSWORD` is empty. When enabled, every WebUI route and `/api/*` route requires a valid session except `/health`, the login page, and the login API.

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
- Configure Uvicorn to trust proxy headers only from the local reverse proxy.
- Add request rate limiting and access logging at the reverse proxy; the application does not provide distributed login throttling.

## Sessions and CSRF

- Sessions are signed with HMAC-SHA256 and require no additional Python package.
- Cookies are `HttpOnly` and `SameSite=Strict`, and become `Secure` on HTTPS requests.
- State-changing requests still pass the same-origin Origin check.
- Changing the password or `GROK_REGISTER_SESSION_SECRET` invalidates existing sessions immediately.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/auth/status` | Returns whether authentication is enabled and the current session state |
| `POST` | `/api/auth/login` | Signs in with JSON `{"username":"...","password":"..."}` |
| `POST` | `/api/auth/logout` | Clears the current session |

## Docker example

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
docker compose up -d
```

Do not commit real passwords, session secrets, internal hostnames, or account data to the repository, image, or commit history.
