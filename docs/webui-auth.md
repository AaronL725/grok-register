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

`GROK_REGISTER_AUTH_PASSWORD` 为空时保持本机无鉴权模式；配置非本机 Host 时必须启用鉴权，否则服务返回 503。启用后，除 `/health`、登录页及其静态资源、鉴权状态和登录/退出接口外，其余 WebUI API 均要求有效会话。

## 配置项

| 变量 | 说明 |
| --- | --- |
| `GROK_REGISTER_AUTH_USERNAME` | 管理员用户名，默认 `admin` |
| `GROK_REGISTER_AUTH_PASSWORD` | 登录密码；设置后启用鉴权 |
| `GROK_REGISTER_SESSION_SECRET` | 会话签名密钥，启用鉴权时必填，至少 16 字节 |
| `GROK_REGISTER_SESSION_TTL_SECONDS` | 会话有效期，默认 `43200` 秒；限制在 5 分钟到 7 天之间 |
| `GROK_REGISTER_ALLOWED_HOSTS` | 允许的 Host，逗号分隔；填写明确域名或 IP，不要包含协议 |

## 反向代理要求

- 只在反向代理层暴露 HTTPS，不要直接公开 `127.0.0.1:8092`。
- 保留客户端请求的 `Host`，并设置 `X-Forwarded-Proto: https`。
- 确保 Uvicorn 只信任明确指定的本机反向代理来源，不使用通配符。Compose 默认仅信任 127.0.0.1；其他可信代理来源需要管理员显式配置 `GROK_REGISTER_FORWARDED_ALLOW_IPS`。
- 在反向代理层增加请求速率限制和访问日志；应用内登录接口不提供分布式限流。

## 会话与 CSRF

- 会话使用 HMAC-SHA256 签名，不依赖额外 Python 包。
- Cookie 使用 `HttpOnly`、`SameSite=Strict`，HTTPS 请求下自动加 `Secure`。
- 状态变更请求仍经过同源 Origin 检查。
- 修改密码或 `GROK_REGISTER_SESSION_SECRET` 会使旧会话失效。退出登录会在服务端注销当前会话。
- 会话保存在单进程内存中，服务重启后需重新登录。当前 WebUI 不支持多 Uvicorn Worker 或多副本共享会话。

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
