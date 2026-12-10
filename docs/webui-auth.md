# WebUI 登录鉴权

WebUI 默认保持仅本机使用，不要求登录。需要把 WebUI 放到反向代理后面供受控设备访问时，可以启用单管理员登录。

## 启用方式

设置以下环境变量后重启服务：

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_SESSION_TTL_SECONDS=43200
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
```

`GROK_REGISTER_AUTH_PASSWORD` 为空时不会启用鉴权。设置后，除 `/health`、登录页和登录接口外，WebUI 与 `/api/*` 都要求有效会话。

## 配置项

| 变量 | 说明 |
| --- | --- |
| `GROK_REGISTER_AUTH_USERNAME` | 管理员用户名，默认 `admin` |
| `GROK_REGISTER_AUTH_PASSWORD` | 登录密码；设置后启用鉴权 |
| `GROK_REGISTER_SESSION_SECRET` | 会话签名密钥，启用鉴权时必填，至少 16 字节 |
| `GROK_REGISTER_SESSION_TTL_SECONDS` | 会话有效期，默认 `43200` 秒；限制在 5 分钟到 7 天之间 |
| `GROK_REGISTER_ALLOWED_HOSTS` | 允许的 Host，逗号分隔；填写反向代理使用的域名或 IP，不要包含协议 |

## 反向代理要求

- 只在反向代理层暴露 HTTPS，不要直接公开 `127.0.0.1:8092`。
- 保留客户端请求的 `Host`，并设置 `X-Forwarded-Proto: https`。
- 确保 Uvicorn 只信任本机反向代理传来的代理头。
- 在反向代理层增加请求速率限制和访问日志；应用内登录接口不提供分布式限流。

## 会话与 CSRF

- 会话使用 HMAC-SHA256 签名，不依赖额外 Python 包。
- Cookie 使用 `HttpOnly`、`SameSite=Strict`，HTTPS 请求下自动加 `Secure`。
- 状态变更请求仍经过同源 Origin 检查。
- 修改密码或 `GROK_REGISTER_SESSION_SECRET` 会立即使旧会话失效。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/auth/status` | 返回是否启用鉴权以及当前会话状态 |
| `POST` | `/api/auth/login` | 使用 JSON `{"username":"...","password":"..."}` 登录 |
| `POST` | `/api/auth/logout` | 清除当前会话 |

## Docker 示例

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
docker compose up -d
```

不要把真实密码、会话密钥或内部域名写入仓库、镜像或提交记录。
