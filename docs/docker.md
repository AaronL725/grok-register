# Docker 部署

[项目首页](../README.md) · [English](docker.en.md)

配置来自 [Compose 文件](../compose.yaml) 和[首次启动脚本](../docker/entrypoint.sh)。已存在的配置卷不会随镜像重建而重置。

Docker 版本提供 **React WebUI + FastAPI + headless Chromium**。容器不提供 Tk GUI。

## 要求

- Docker Engine
- Docker Compose v2
- AMD64 / x86_64 主机。当前镜像只验证 AMD64，暂不承诺 ARM64 原生支持。
- 至少为 Chromium 分配 1 GB shared memory（Compose 已配置）。

## 启动

在仓库根目录执行：

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 app
```

打开：

```text
http://127.0.0.1:8092
```

首次启动时，entrypoint 会将 `config.docker.example.json` 复制到持久化配置卷。之后可以直接在 WebUI 的设置页面修改并保存配置。

## 受控远程访问

WebUI 默认没有登录鉴权。需要经反向代理远程访问时，必须同时启用登录鉴权并保留 HTTPS：

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
docker compose up -d
```

不要直接把 `127.0.0.1:8092` 改为公网监听。反向代理应保留 `Host`、设置 `X-Forwarded-Proto: https`，并在代理层增加访问控制和速率限制。完整说明见 [WebUI 登录鉴权](webui-auth.md)。

Compose 默认仅信任 `127.0.0.1` 的转发头。需要其他可信本机代理来源时，可显式配置 `GROK_REGISTER_FORWARDED_ALLOW_IPS`；不要使用 `*`。配置非本机 Host 必须同时启用鉴权。

## 使用已发布的 GHCR 镜像

如果不想在本机编译镜像，可以直接拉取 GitHub Container Registry 中的版本：

```bash
export GROK_REGISTER_IMAGE=ghcr.io/aaronl725/grok-register:latest
docker compose pull
docker compose up -d --no-build
```

将 `latest` 替换为指定版本（例如 `1.2.3` 或 `1.2.3-rc.1`），即可固定使用某个发布版本。稳定版会生成 `v1.2.3`、`1.2.3`、`1.2`、`1`、`latest` 和 `sha-<commit>` 标签；预发布版保留版本标签及 SHA 标签，不会更新 `latest`。

### 维护者发布流程

以下命令会触发发布，部署现有镜像时请跳过。

```bash
git tag -a v1.2.3 -m "v1.2.3"
git push origin v1.2.3
```

GitHub Actions 会先运行完整测试，再构建并发布 AMD64 镜像，最后创建带自动生成变更说明的 GitHub Release。首次发布后，请在 GitHub Packages 中确认容器包的可见性；若希望匿名拉取，需要将包设置为 Public。

## 持久化数据

Compose 创建两个命名卷：

| 卷 | 内容 |
| --- | --- |
| `grok-register-config` | `config.json` |
| `grok-register-data` | SQLite 数据库、账号 TXT/pending、邮箱凭据、Outlook 邮箱池、风控隔离文件、代理状态、Token、CPA 凭据和浏览器截图 |

容器重建或执行 `docker compose down` 不会删除数据卷。

**不要执行 `docker compose down -v`，除非确实要删除全部持久化数据。**

### 检查配置卷

检查文件是否可读，避免将配置中的密钥打印到终端。

```bash
docker compose exec app test -r /app/config/config.json
```

以下操作会覆盖容器配置。先备份原文件并核对容器路径，再按需执行。

```bash
docker compose cp ./config.json app:/app/config/config.json
docker compose exec -u root app chown grok:grok /app/config/config.json
docker compose restart app
```

### 备份与恢复

先结束正在执行的任务并停止所有使用这些数据卷的服务。SQLite 使用 WAL 模式，运行中直接归档数据目录不能保证一致性。以下命令在服务停止期间通过一次性容器只读归档持久化卷：

```bash
docker compose stop app
docker compose run --rm --no-deps -T --entrypoint tar app -czf - -C /app/config . > grok-register-config.tar.gz
docker compose run --rm --no-deps -T --entrypoint tar app -czf - -C /app/data . > grok-register-data.tar.gz
docker compose start app
```

请确认两个归档命令均成功后再使用备份。恢复备份时也必须停止所有数据库使用者，恢复完整的数据卷（不要混用不同备份的 SQLite 主文件和 WAL 文件），然后重新启动服务。自定义卷外路径需单独备份。

## 运行说明

- Chromium 在容器中以 headless 模式运行；CPA 的 `cpa_headless` 也默认为 `true`。
- 容器以非 root 用户运行。为兼容容器内 Chromium，Docker 环境会显式设置 `--no-sandbox`。
- WebUI 端口只绑定宿主机 `127.0.0.1`，不会默认暴露到局域网或公网。
- 镜像包含 Chromium 和 WebUI 所需 Python 依赖。基础镜像不包含可选的 `sing-box`；如果使用 VLESS、VMess、Trojan、Hysteria2、TUIC 或 Shadowsocks 节点，需要额外挂载 AMD64 sing-box 二进制，并在配置中设置 `proxy_singbox_path`。
- 可将代理源文件复制到持久化目录，再在 WebUI 中设置绝对路径：
  ```bash
  docker compose cp ./proxies.txt app:/app/data/proxies.txt
  ```
- 高级代理协议需要额外挂载 Linux AMD64 sing-box 二进制。先确保宿主机文件具有可执行权限，再在 Compose 中增加：
  ```yaml
  services:
    app:
      volumes:
        - ./sing-box:/usr/local/bin/sing-box:ro
  ```
  然后在 WebUI 将 `proxy_singbox_path` 设置为 `/usr/local/bin/sing-box`。
- Docker 版本面向 WebUI 使用，不提供桌面 Tk GUI。

## 常用命令

```bash
# 查看状态
docker compose ps

# 查看日志
docker compose logs -f app

# 重启
docker compose restart app

# 停止容器，但保留配置和数据
docker compose down

# 重新构建
docker compose build --no-cache
docker compose up -d
```

健康检查通过容器内的 `/health` 接口完成，不会启动浏览器、注册流程或外部账号操作。
