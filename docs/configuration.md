# 配置参考

[项目首页](../README.md) · [English](configuration.en.md)

从 [完整模板](../config.example.json) 查找字段，用 [程序默认值](../app_config.py) 核对未填写时的行为。Docker 首次启动读取 [容器模板](../config.docker.example.json)。配置文件必须是 JSON 对象，修改前请备份。

AdsPower CLI 的诊断、人工验收与批量注册调度见 [AdsPower CLI 说明](adspower-cli.md)。注册集成默认关闭，仅在 Linux 专用运行时且显式启用 `adspower_managed_cli_registration` 后生效。

项目启动时做结构校验，真正开始任务时再检查当前启用功能所需字段，因此可以先打开 GUI / WebUI 再逐步配置。

下文示例是局部 JSON 配置。示例域名、密钥和密码均为占位值。请在本机替换，勿将真实值提交到仓库或 Issue。

## 基础配置

| 配置项 | 说明 |
| --- | --- |
| `database_path` | SQLite 文件，默认 `./data/grok-register.sqlite3` |
| `email_provider` | `duckmail` / `yyds` / `cloudflare` / `cloudmail` / `outlook` |
| `register_count` | 本批次注册数量 |
| `enable_nsfw` | 注册后是否尝试开启 NSFW |
| `sso_risk_gate_enabled` | 入库前是否检查 grok.com `botFlagSource` / `policy=deny`，默认 `true` |
| `sso_risk_rejected_file` | 被风控隔离的 SSO 记录文件，默认 `./sso_risk_rejected.txt` |
| `user_agent` | Chromium 和请求使用的 User-Agent |
| `proxy_mode` | `auto` / `direct` / `single` / `pool` |
| `proxy` | 单代理地址；`auto` 模式下留空即直连 |
| `multi_thread_enabled` | 是否启用并发注册，默认 `false` |
| `multi_thread_workers` | 并发 worker 数，范围 `1–8` |
| `adspower_managed_cli_registration` | 是否让批量注册租用已选 AdsPower 环境；默认 `false`，要求 `proxy_mode=direct` |

## 邮箱服务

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

`yyds_api_key` 和 `yyds_jwt` 至少填写一个。

### Outlook 邮箱池

Outlook 模式使用已经存在、可通过 OAuth2 读取邮件的 Outlook / Microsoft 邮箱，不负责创建 Microsoft 邮箱。配置中只保存邮箱池文件路径：

```json
{
  "email_provider": "outlook",
  "outlook_accounts_file": "./output/mailboxes/outlook-accounts.txt"
}
```

邮箱池每行格式：

```text
email----password----clientId----refreshToken----auto
```

最后一列可选，支持 `auto` / `imap` / `graph`；省略时默认 `auto`。也兼容用 `|` 分隔的相同字段。`password` 字段会保留在池记录中，但验证码读取使用 `clientId + refreshToken` 获取 OAuth2 access token。

- `auto`：提交邮箱前分别建立 IMAP 与 Graph 的发送前游标；每轮**依次检查**通过预检的通道，并非并行执行。
- `imap`：通过 `outlook.office365.com:993` + XOAUTH2 读取收件箱、垃圾邮件、归档等常见文件夹；使用 `UIDVALIDITY + UID` 作为稳定增量游标，而不是易受删除/移动邮件影响的邮件数量或 sequence number。文件夹 LIST 结果和预检阶段的 IMAP 连接/access token 会在短暂验证码窗口内复用，断线或认证失效时再重连/刷新。
- `graph`：通过 Microsoft Graph 同时监控 `Inbox` 与 `JunkEmail`；使用 immutable message ID + `receivedDateTime` 的发送前游标，日常轮询只拉取轻量消息前沿，确认有新邮件后才读取正文。
- Microsoft OAuth/Graph 对超时、连接错误、`429` 和 `5xx` 做有限重试；`429` 优先遵守 `Retry-After`，其余使用带 jitter 的指数退避，并限制 Microsoft HTTP 并发。
- 验证码仅在明确验证码语境，或发件人确认为 xAI/Grok 官方域名时提取，避免把普通工单号等 `ABC-123` 文本误识别成 OTP。
- 每个邮箱在单次注册任务中最多领取一次；多线程 worker 共用同一个任务级分配器。邮箱会话使用一次性 opaque handle，开始取码后即失效，取码结束立即释放内存中的邮箱状态/access token。
- 无法建立安全发送前游标的邮箱不会提交注册；若请求注册数量大于邮箱池有效账号数，本次任务会自动限制为邮箱池容量。
- Outlook 的 access token / refresh token 不会写入 `mail_credentials.txt` 或 `config.json`；OAuth 刷新返回新 refresh token 时，会尝试更新邮箱池文件。邮箱池原子写入并尽量设为 `0600`，且已加入 `.gitignore`。

GUI 的“管理 Outlook 邮箱池”和 WebUI 邮箱池编辑区都提供健康检查，可在不触发 xAI 注册的情况下验证各邮箱的 IMAP/Graph 可用性；检查结果只返回邮箱、模式、通道状态和文件夹等安全元数据。Web 接口仅监听本机，并对邮箱池相关响应设置 `no-store`。

### Cloudflare 临时邮箱

常用字段：

| 配置项 | 说明 |
| --- | --- |
| `cloudflare_api_base` | 邮箱 API 根地址 |
| `cloudflare_api_key` | 与 `cloudflare_auth_mode` 配套使用的认证凭据：`none` 时可留空；`bearer` 时作为 Bearer Token；`x-api-key` 时作为 `X-API-Key`；`x-admin-auth` 时作为 Admin Password；`query-key` 时作为 URL `key` 参数 |
| `cloudflare_auth_mode` | `none` / `bearer` / `x-api-key` / `x-admin-auth` / `query-key` |
| `cloudflare_path_accounts` | 创建邮箱接口 |
| `cloudflare_path_messages` | 邮件列表接口 |
| `defaultDomains` | 默认收信域名；多个域名用英文逗号分隔 |

匿名创建示例：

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

Admin 创建示例：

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

### Cloud Mail 无人收件模式

```json
{
  "email_provider": "cloudmail",
  "cloudmail_api_base": "https://mail.example.com",
  "cloudmail_public_token": "public API Token",
  "cloudmail_domains": "example.com,example.net",
  "cloudmail_path_messages": "/api/public/emailList"
}
```

Cloud Mail 的 Public Token 直接放在 `Authorization` 请求头中，不需要添加 `Bearer` 前缀。上游当前只保存一个全局 Public Token，因此重新生成 token 后旧 token 会失效。

程序会在当前注册 slot / Proxy Lease 建立后、浏览器启动前使用同一个网络出口检查 Cloud Mail 鉴权。若遇到 `401 token验证失败`，会在同一出口内等待约 70 秒让 Workers KV 收敛，不会切换代理、自动生成新 token 或尝试其它鉴权格式。

如果等待窗口结束后仍持续返回 401，请检查 `cloudmail_api_base`、Public Token，以及 Cloud Mail Worker 实际绑定的 KV namespace 是否属于同一部署实例；不要连续重复生成 token。错误日志只记录 token 长度和 SHA-256 短指纹，不会输出完整 Public Token。

## 代理与代理池

默认：

```json
{
  "proxy_mode": "auto",
  "proxy": ""
}
```

`auto` 用于兼容传统单代理配置：`proxy` 为空时直连，非空时使用该代理。

### 单代理

原生代理：

```json
{
  "proxy_mode": "single",
  "proxy": "http://user:password@127.0.0.1:7890"
}
```

`single` 也可以直接填写受支持的高级协议 URI；高级协议需要本机可执行的 `sing-box`。

### 代理池

```json
{
  "proxy_mode": "pool",
  "proxy_fallback": "none",
  "proxy_pool_file": "./proxies.txt",
  "proxy_pool_subscription_url": ""
}
```

代理源支持普通文本或整份 Base64 编码，解码后可以混合：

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

支持 HTTP(S)、SOCKS4/5、VLESS、VMess、Trojan、Hysteria2、TUIC 和 Shadowsocks，可使用本地文件或 HTTP(S) 订阅（含 Base64）。支持固定/旋转入口、`{account}`、节点探测、冷却与并发限制。

代理按需启动：HTTP/SOCKS 通过原生出口或 `LocalProxyBridge`，高级协议使用 sing-box；空闲 runtime 默认缓存 120 秒、最多 32 个（可在配置中调整）。

同一个账号 attempt 内，浏览器、邮箱、NSFW 和默认 CPA 保持同一个 Lease。等待验证码期间若确认尚未取得可用验证码，会在同一个 Lease 内更换邮箱重试；一旦进入验证码填写/提交阶段，后续异常不会再通过换邮箱或换代理重放注册，而会按“结果不确定”处理。

完整参数、协议映射、运行时和健康度规则见 [`docs/proxy-pool.md`](proxy-pool.md)。

## 可选多线程注册

默认关闭；需要并发时：

```json
{
  "multi_thread_enabled": true,
  "multi_thread_workers": 4
}
```

- worker 范围 `1–8`，实际数量不会超过 `register_count`。
- 每个 worker 使用独立邮箱模块和浏览器运行状态。
- 共享输出使用锁保护。
- 代理健康状态由所有 worker 共享，但每个账号拥有独立 Proxy Lease。

## grok2api token 入池

所有入池功能都是可选的。

### 本地池

```json
{
  "grok2api_auto_add_local": true,
  "grok2api_local_token_file": "",
  "grok2api_pool_name": "ssoBasic"
}
```

### 远端池

远端支持两种凭据方式，二选一：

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

两套远端凭据不能同时填写。新版管理员账号/密码模式对非本机地址强制要求 HTTPS；`localhost` / `127.0.0.1` / `::1` 可以使用 HTTP。旧版 `app_key` 兼容接口当前接受 HTTP/HTTPS，但远程部署仍建议使用 HTTPS。

## CPA / xAI OIDC 导出

**默认开启**，但属于注册成功后的独立 OAuth 后处理，可能延长单个 worker 的运行时间。不需要时设置 `cpa_export_enabled=false`。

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

- `cpa_copy_to_hotload=true` 时必须填写 `cpa_hotload_dir`。
- 显式 `cpa_proxy` 始终优先。
- 未配置 `cpa_proxy` 且当前账号使用 Proxy Lease 时，CPA 会继承同一个出口，包括高级协议对应的 localhost runtime。
- CPA 导出失败只记录后处理警告，不会删除已保存账号。
