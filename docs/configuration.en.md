# Configuration reference

[Project home](../README.en.md) · [简体中文](configuration.md)

Use the [full template](../config.example.json) to find fields and [application defaults](../app_config.py) to check omitted values. Docker reads the [container template](../config.docker.example.json) on first start. Back up the file before editing and keep a JSON object at the top level.

See [AdsPower CLI integration](adspower-cli.en.md) for diagnostics, manual acceptance and batch registration scheduling. Registration scheduling is disabled by default and requires the verified Linux-only managed runtime plus explicit `adspower_managed_cli_registration` opt-in.

The project performs structural validation at startup and checks fields required by currently enabled features only when a task actually starts. This allows you to open the GUI / WebUI first and configure the project incrementally.

Examples below are partial JSON objects. Replace example domains and secret placeholders locally. Keep secrets out of commits and issue reports.

## Basic configuration

| Setting | Description |
| --- | --- |
| `database_path` | SQLite file, default `./data/grok-register.sqlite3` |
| `email_provider` | `duckmail` / `yyds` / `cloudflare` / `cloudmail` / `outlook` |
| `register_count` | Number of registrations in the current batch |
| `enable_nsfw` | Whether to attempt to enable NSFW after registration |
| `sso_risk_gate_enabled` | Whether to check grok.com `botFlagSource` / `policy=deny` before storage; default `true` |
| `sso_risk_rejected_file` | File for quarantined SSO records; default `./sso_risk_rejected.txt` |
| `user_agent` | User-Agent used by Chromium and HTTP requests |
| `proxy_mode` | `auto` / `direct` / `single` / `pool` |
| `proxy` | Single proxy address; in `auto` mode, leave empty for a direct connection |
| `multi_thread_enabled` | Whether concurrent registration is enabled; default `false` |
| `multi_thread_workers` | Number of concurrent workers, range `1–8` |
| `adspower_managed_cli_registration` | Whether batch registration may lease selected AdsPower profiles; default `false`, requires `proxy_mode=direct` |

## Email services

### DuckMail

```json
{
  "email_provider": "duckmail",
  "duckmail_api_key": ""
}
```

### YYDS

```json
{
  "email_provider": "yyds",
  "yyds_api_key": "",
  "yyds_jwt": ""
}
```

At least one of `yyds_api_key` and `yyds_jwt` must be provided.

### Outlook mailbox pool

Outlook mode uses existing Outlook / Microsoft mailboxes that can be read through OAuth2. It does not create Microsoft mailboxes. The configuration stores only the mailbox-pool file path:

```json
{
  "email_provider": "outlook",
  "outlook_accounts_file": "./output/mailboxes/outlook-accounts.txt"
}
```

Each line in the mailbox pool uses the following format:

```text
email----password----clientId----refreshToken----auto
```

The final column is optional and supports `auto` / `imap` / `graph`; if omitted, it defaults to `auto`. The same fields separated by `|` are also supported. The `password` field is retained in the pool record, but verification-code retrieval uses `clientId + refreshToken` to obtain an OAuth2 access token.

- `auto`: Before email submission, establishes independent IMAP and Graph pre-send cursors. Each polling cycle **checks the available channels sequentially**, not in parallel.
- `imap`: Reads Inbox, Junk, Archive, and other common folders through `outlook.office365.com:993` + XOAUTH2. It uses `UIDVALIDITY + UID` as a stable incremental cursor instead of message counts or sequence numbers that can shift when messages are deleted or moved. Folder LIST results plus the IMAP connection/access token established during preflight are reused during the short verification-code window, and reconnected/refreshed only after disconnects or authentication expiry.
- `graph`: Monitors both `Inbox` and `JunkEmail` through Microsoft Graph. It uses immutable message ID + `receivedDateTime` as the pre-send cursor, polls only lightweight message-frontier data during normal operation, and reads the message body only after a new message is confirmed.
- Microsoft OAuth/Graph performs limited retries for timeouts, connection errors, `429`, and `5xx`. `429` responses honor `Retry-After` where possible; other retries use exponential backoff with jitter, and Microsoft HTTP concurrency is limited.
- Verification codes are extracted only in explicit verification-code contexts, or when the sender is confirmed to belong to an official xAI/Grok domain, preventing ordinary ticket IDs such as `ABC-123` from being misidentified as OTPs.
- Each mailbox can be allocated at most once per registration task. Multi-worker registration shares a task-level allocator. Mailbox sessions use one-time opaque handles that expire when verification-code retrieval begins; mailbox state/access tokens are released from memory immediately after retrieval ends.
- A mailbox without a safe pre-send cursor is not submitted for registration. If the requested registration count exceeds the number of valid mailboxes in the pool, the task is automatically capped at the pool capacity.
- Outlook access/refresh tokens are not saved in `mail_credentials.txt` or `config.json`. When OAuth returns a rotated refresh token, the app attempts to update the mailbox-pool file. Pool writes are atomic, use `0600` permissions where possible, and the path is covered by `.gitignore`.

The GUI's "Manage Outlook Mailbox Pool" and the WebUI mailbox-pool editor both provide health checks that can verify each mailbox's IMAP/Graph availability without triggering xAI registration. Results return only safe metadata such as email address, mode, channel status, and folders. The Web interface listens only on localhost and sets `no-store` on mailbox-pool-related responses.

### Cloudflare temporary email

Common fields:

| Setting | Description |
| --- | --- |
| `cloudflare_api_base` | Mail API base URL |
| `cloudflare_api_key` | Authentication credential paired with `cloudflare_auth_mode`: may be empty for `none`; used as Bearer Token for `bearer`; as `X-API-Key` for `x-api-key`; as Admin Password for `x-admin-auth`; or as the URL `key` parameter for `query-key` |
| `cloudflare_auth_mode` | `none` / `bearer` / `x-api-key` / `x-admin-auth` / `query-key` |
| `cloudflare_path_accounts` | Mailbox-creation endpoint |
| `cloudflare_path_messages` | Message-list endpoint |
| `defaultDomains` | Default receiving domains; separate multiple domains with commas |

Anonymous creation example:

```json
{
  "email_provider": "cloudflare",
  "cloudflare_api_base": "https://worker.example.com",
  "cloudflare_api_key": "",
  "cloudflare_auth_mode": "none",
  "cloudflare_path_accounts": "/api/new_address",
  "cloudflare_path_messages": "/api/mails",
  "defaultDomains": "example.com"
}
```

Admin creation example:

```json
{
  "email_provider": "cloudflare",
  "cloudflare_api_base": "https://worker.example.com",
  "cloudflare_api_key": "your ADMIN_PASSWORD",
  "cloudflare_auth_mode": "x-admin-auth",
  "cloudflare_path_accounts": "/admin/new_address",
  "cloudflare_path_messages": "/api/mails",
  "defaultDomains": "example.com"
}
```

### Cloud Mail no-inbox mode

```json
{
  "email_provider": "cloudmail",
  "cloudmail_api_base": "https://mail.example.com",
  "cloudmail_public_token": "public API Token",
  "cloudmail_domains": "example.com,example.net",
  "cloudmail_path_messages": "/api/public/emailList"
}
```

Cloud Mail's Public Token is placed directly in the `Authorization` header without a `Bearer` prefix. The upstream service currently stores only one global Public Token, so regenerating the token invalidates the old one.

After the current registration slot / Proxy Lease is established and before the browser starts, the program checks Cloud Mail authentication through the same network exit. If it receives `401 token validation failed`, it waits about 70 seconds on the same exit for Workers KV convergence; it does not switch proxies, automatically generate a new token, or try alternate authentication formats.

If 401 responses persist after the waiting window, check `cloudmail_api_base`, the Public Token, and whether the KV namespace actually bound to the Cloud Mail Worker belongs to the same deployment instance. Do not repeatedly regenerate tokens. Error logs record only the token length and a short SHA-256 fingerprint, never the full Public Token.

## Proxy & Proxy Pool

Default:

```json
{
  "proxy_mode": "auto",
  "proxy": ""
}
```

`auto` preserves compatibility with the legacy single-proxy configuration: when `proxy` is empty, the connection is direct; when it is non-empty, that proxy is used.

### Single proxy

Native proxy:

```json
{
  "proxy_mode": "single",
  "proxy": "http://user:password@127.0.0.1:7890"
}
```

`single` can also accept a supported advanced-protocol URI directly; advanced protocols require a local executable `sing-box`.

### Proxy pool

```json
{
  "proxy_mode": "pool",
  "proxy_fallback": "none",
  "proxy_pool_file": "./proxies.txt",
  "proxy_pool_subscription_url": ""
}
```

Proxy sources can be plain text or an entire Base64-encoded document. After decoding, they may contain mixed protocols:

```text
http://...
socks5://...
vless://...
vmess://...
trojan://...
hysteria2://...
tuic://...
ss://...
```

Supported sources include HTTP(S), SOCKS4/5, VLESS, VMess, Trojan, Hysteria2, TUIC, and Shadowsocks, from local files or HTTP(S) subscriptions (including Base64). Fixed/rotating endpoints, `{account}`, probes, cooldowns, and concurrency limits are available.

Runtimes start on demand. HTTP/SOCKS use native endpoints or `LocalProxyBridge`, while advanced protocols use sing-box. Idle runtimes are cached for 120 seconds by default, up to 32 entries; both limits are configurable.

Within a single account attempt, the browser, email, NSFW, and default CPA all stay on the same Lease. While waiting for a verification code, if no usable code has been obtained, the program may retry with a different email address while staying on the same Lease. Once verification-code entry/submission begins, later exceptions do not replay the registration by switching email or proxy; they are treated as an "outcome uncertain" state.

For complete parameters, protocol mappings, runtime behavior, and health rules, see [`docs/proxy-pool.en.md`](proxy-pool.en.md).

## Optional Multi-Worker Registration

Concurrency is disabled by default. To enable it:

```json
{
  "multi_thread_enabled": true,
  "multi_thread_workers": 4
}
```

- Worker count ranges from `1–8` and never exceeds `register_count`.
- Each worker uses its own email module and browser runtime state.
- Shared outputs are protected by locks.
- Proxy health state is shared across all workers, while each account has an independent Proxy Lease.

## grok2api Token Pool

All pool-insertion features are optional.

### Local pool

```json
{
  "grok2api_auto_add_local": true,
  "grok2api_local_token_file": "",
  "grok2api_pool_name": "ssoBasic"
}
```

### Remote pool

Remote mode supports two credential methods; choose one:

1. `grok2api_remote_app_key`
2. `grok2api_remote_admin_username` + `grok2api_remote_admin_password`

```json
{
  "grok2api_auto_add_remote": true,
  "grok2api_remote_base": "https://service.example.com",
  "grok2api_remote_app_key": "",
  "grok2api_remote_admin_username": "admin",
  "grok2api_remote_admin_password": "your administrator password",
  "grok2api_pool_name": "ssoBasic",
  "grok2api_allow_legacy_full_save": false
}
```

The two remote credential methods cannot be configured at the same time. The newer admin username/password mode requires HTTPS for non-local addresses; `localhost` / `127.0.0.1` / `::1` may use HTTP. The legacy `app_key` compatibility endpoint currently accepts HTTP/HTTPS, although HTTPS is still recommended for remote deployments.

## CPA / xAI OIDC Export

**Enabled by default.** This is a separate OAuth post-processing step after registration that can extend the worker's runtime. Set `cpa_export_enabled=false` if you do not need it.

```json
{
  "cpa_export_enabled": true,
  "cpa_auth_dir": "./cpa_auths",
  "cpa_copy_to_hotload": false,
  "cpa_hotload_dir": "",
  "cpa_base_url": "https://cli-chat-proxy.grok.com/v1",
  "cpa_proxy": "",
  "cpa_headless": false,
  "cpa_force_standalone": true,
  "cpa_mint_timeout_sec": 300,
  "cpa_mint_cookie_inject": true,
  "cpa_oidc_request_timeout_sec": 15,
  "cpa_oidc_poll_timeout_sec": 15,
  "api_reverse_tools": ""
}
```

- `cpa_copy_to_hotload=true` requires `cpa_hotload_dir`.
- An explicit `cpa_proxy` always takes priority.
- If `cpa_proxy` is not configured and the current account uses a Proxy Lease, CPA inherits the same exit, including localhost runtimes for advanced protocols.
- CPA export failures are recorded only as post-processing warnings and do not delete saved accounts.
