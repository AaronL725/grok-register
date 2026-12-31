<div align="center">

[![Grok Register — GUI, CLI and WebUI registration automation toolkit](assets/banner.png)](https://github.com/AaronL725/grok-register)

<p><strong>简体中文</strong> | <a href="README.en.md">English</a></p>

Grok Register 是基于 Python 和 Chromium 的注册自动化工具，提供 GUI、CLI、WebUI、五种邮箱来源、可选并发与代理池，并支持 SSO 风控、账号持久化、pending 恢复、grok2api 入池和 CPA/OIDC 导出。

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/Interface-GUI%20%2B%20CLI%20%2B%20WebUI-success.svg" alt="GUI + CLI + WebUI">
  <a href="https://linux.do"><img src="https://img.shields.io/badge/Join-linux.do-orange" alt="linux.do"></a>
</p>

<p align="center">
 <a href="https://www.star-history.com/aaronl725/grok-register">
  <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/badge?repo=AaronL725/grok-register&theme=dark" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/badge?repo=AaronL725/grok-register" />
   <img alt="Star History Rank" src="https://api.star-history.com/badge?repo=AaronL725/grok-register" />
  </picture>
 </a>
</p>

</div>

---

> [!IMPORTANT]
> 本项目仅用于自动化流程研究、测试环境验证和个人学习。使用者应自行遵守目标网站服务条款、当地法律法规和第三方服务限制。请勿将本项目用于滥用、绕过平台限制或未经授权的商业用途。

## 目录

- [项目功能](#项目功能)
- [快速开始](#快速开始)
- [工作台导览](#工作台导览)
- [配置说明](#配置说明)
- [依赖健康检查](#依赖健康检查)
- [数据保存与恢复](#数据保存与恢复)
- [Docker 运维](#docker-运维)
- [WebUI 访问控制](#webui-访问控制)
- [故障排查](#故障排查)
- [项目结构](#项目结构)
- [AI Agent 协作指南](#ai-agent-协作指南)
- [专题文档](#专题文档)
- [License](#license)
- [Acknowledgments](#acknowledgments)
- [Star History](#star-history)

## ❤️ 赞助商

<sub>│&nbsp; 广告合作请联系我：<a href="https://qm.qq.com/q/jnxElRk2Zy"><strong><code>2309501984</code></strong></a></sub>

<details open>
<summary>点击折叠</summary>

<table width="100%">
  <tr>
    <td width="100%">
      <a href="https://www.ipwo.net/?ref=githubgrokregister">
        <img alt="IPWO住宅代理" src="./assets/ipwo-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>需要稳定的住宅IP？试试<a href="https://www.ipwo.net/?ref=githubgrokregister">IPWO</a>住宅代理。<br>
        覆盖<strong><code>195+</code></strong>国家和地区<br>
        真实住宅IP资源<br>
        支持HTTP / HTTPS / SOCKS5<br>
        静态IP低至<strong><code>9.9元/条/月</code></strong><br>
        适用于自动化注册、账号管理、数据采集及跨境业务场景，可与浏览器自动化工具和代理池灵活搭配。免费试用，折扣码：<strong><code>0205</code></strong> 即可减免<strong><code>10%</code></strong></sub></p>
    </td>
  </tr>
  <tr>
    <td width="100%">
      <a href="https://www.adspower.net/share/ZD0o6F">
        <img alt="AdsPower指纹浏览器" src="./assets/adspower-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>AdsPower指纹浏览器，全球1000万+出海用户优选的多账号安全管理工具。<br>
        为每个账号创建独立浏览器环境，一台电脑就能安全管理上千个账号，有效降低封号风险，适用于一切账号多开和 IP 隔离业务。<br>
        通过以下链接注册AdsPower，免费领【10环境-周卡】会员一张（在客户端左下角“免费试用”中手动激活领取）：<a href="https://www.adspower.net/share/ZD0o6F"><strong><code>ZD0o6F</code></strong></a>
      </sub></p>
    </td>
  </tr>
  <tr>
    <td width="100%">
      <a href="https://vmcardio.com/zh/register?code=OPLFY8E5WC">
        <img alt="VMcard · AI代开专用虚拟卡" src="./assets/vmcard-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>VMcard · AI代开专用虚拟卡<br>
        面向AI订阅工作室及中转站站长，支持ChatGPT Plus/Pro、Claude、Gemini、Cursor等AI订阅及批量代开。提供多地区Visa/Mastercard卡段，支持USDT充值、批量开卡及API自动化管理，开卡仅需<strong><code>$1/张</code></strong>，充值费率<strong><code>1%</code></strong>，可凭业务流水联系<a href="https://t.me/Vmcardio_yuki">商务经理</a>申请专属费率。
      </sub></p>
    </td>
  </tr>
</table>

</details>

## 项目功能

- **运行前**　离线检查配置和本地依赖，需要时再手动发起联网检查。
- **运行中**　在控制台查看进度和日志。使用命令行时，页面交互仍由 Chromium 完成。
- **运行后**　在账号管理与任务历史中查看记录、失败阶段和截图。SQLite 保存主记录，兼容导出和可选集成的结果单独记录。

### 选择操作入口

| 入口 | 适合的场景 | 需要准备 |
| --- | --- | --- |
| GUI | 桌面配置与日志查看 | Python + Tkinter |
| CLI | 检查依赖与恢复文件 | Python |
| WebUI | 查看任务、账号与历史 | Docker 或本地前端构建 |

```mermaid
flowchart TD
    A["首次使用"] --> B["使用打包好的控制台"]
    A --> C["使用本地 Python"]
    B --> D["Docker Compose"]
    C --> E["离线检查"]
    E --> F["桌面或命令行"]
    E --> G["构建 WebUI"]
```

## 快速开始

两条路径都从仓库根目录开始。已有本地副本时，进入该目录即可。

```bash
git clone https://github.com/AaronL725/grok-register.git
cd grok-register
```

### Docker 控制台

在已安装 Docker Compose v2 的 AMD64 主机上，从仓库根目录运行：

```bash
docker compose up -d --build
docker compose ps
```

等待 `app` 健康检查通过，打开 [本机控制台](http://127.0.0.1:8092)。首次启动会初始化配置卷。停止时用 `docker compose down` 保留数据，`-v` 会删除命名卷。详见 [部署与备份](docs/docker.md)。

### 本地 Python 环境

安装 Python 3.9+ 和 Chrome 或 Chromium。桌面界面还需要 Tkinter。在项目根目录创建虚拟环境：

```bash
python -m venv .venv
```

在 macOS 或 Linux 执行 `source .venv/bin/activate`，Windows PowerShell 执行 `.venv\Scripts\Activate.ps1`。然后安装依赖，先做离线检查：

```bash
python -m pip install -r requirements.txt
python grok_register_ttk.py check
```

`Ready` 表示必需的静态检查已通过，外部服务仍可能不可用。看到 `Needs attention` 时，先查看必需项的 `ERROR`，再查阅[健康检查](docs/health-check.md)。上述检查不会启动注册。

| 我要做什么 | 下一步 |
| --- | --- |
| 打开桌面界面 | `python grok_register_ttk.py` |
| 在终端检查任务配置 | `python grok_register_ttk.py cli`，校验通过后仍需输入 `start` 才会运行 |
| 在本机使用 WebUI | 按 [前端构建指南](frontend/README.zh.md) 安装 Web 依赖并构建页面 |
| 从已有环境升级 | 先停止写入并备份配置和数据，再查看 [SQLite 与旧文件](docs/storage.zh.md) |

### 从源码启动 WebUI

使用 Docker 的读者可跳过本节。本地构建需要 Node.js 22.12+，请先激活 Python 虚拟环境。

```bash
python -m pip install -r requirements-web.txt
cd frontend
npm install
npm run build
cd ..
python -m web.server
```

### 检查安装结果

| 检查对象 | 方法 | 预期结果 |
| --- | --- | --- |
| Python | `python --version` | 3.9+ |
| Tkinter | `python -m tkinter` | 在桌面环境打开示例窗口 |
| Docker | `docker compose ps` | 启动完成后显示健康状态 |
| FastAPI | [GET /health](http://127.0.0.1:8092/health) | `{"ok":true}` |
| WebUI | [127.0.0.1:8092](http://127.0.0.1:8092) | 显示工作台或登录页 |

## 工作台导览

第一次打开 WebUI，先在总览中展开“检查”。在其他页面修改设置后，回到总览确认状态。

| 页面 | 在这里可以看到什么 |
| --- | --- |
| 总览 | 当前状态、进度、依赖检查和最近活动 |
| 配置中心 | 当前设置和保存状态 |
| 代理池 | 来源、解析统计与节点状态 |
| 邮箱池 | Outlook 文件、编辑草稿与版本冲突 |
| 运行日志 | 当前会话中的事件和错误 |
| 账号管理 | 已保存记录、授权状态和导出结果 |
| 任务历史 | 过去的批次、失败阶段、诊断截图与重新登录结果 |

### 示例：成功数没变，为什么还有警告？

1. 在**任务历史**找到对应批次，记录时间和失败阶段。
2. 在**账号管理**核对该条记录是否已保存。
3. 如果 SQLite 中已有记录，分别查看 TXT、CPA 和 Grok2API 的结果。
4. 若只有导出失败，检查输出目录的空间与权限。不要重复提交已成功的任务。

## 配置说明

默认读取仓库根目录的 `config.json`，可用 `GROK_REGISTER_CONFIG_FILE` 指向其他文件。没有文件时程序使用默认值。可先打开界面，再填写所需配置。[完整模板](config.example.json) 包含占位值，请勿覆盖已有配置。Docker 使用[独立模板](config.docker.example.json)和数据卷。

> [!IMPORTANT]
> CPA/OIDC 导出默认开启。若不需要，在运行前将 `cpa_export_enabled` 设为 `false`。配置、数据库、导出文件和失败截图可能包含凭据，请勿提交或公开。请勿同时从多个入口启动任务。

### 配置从哪里读取

```mermaid
flowchart TD
    A["启动应用"] --> B["确定配置文件路径"]
    B --> C["文件存在，读取 JSON"]
    B --> D["文件缺失，使用默认值"]
    C --> E["校验结构和字段类型"]
    D --> E
    E --> F["加载界面设置"]
    F --> G["任务启动前检查必填项"]
```

文件不存在与文件损坏的处理不同。遇到 JSON 解析错误时，先保留原文件并修复语法。不要用新模板覆盖唯一副本。

### 最小配置示例

以下片段展示如何关闭可选导出。已有配置时只修改对应字段。

```json
{
  "cpa_export_enabled": false
}
```

示例不含服务凭据。离线检查仍可能报告缺失的依赖。

### 检查本地文件语法

在包含 `config.json` 的目录运行。此命令只检查 JSON 语法，不打印配置值。

```bash
python -c "import json, pathlib; json.loads(pathlib.Path('config.json').read_text(encoding='utf-8')); print('JSON OK')"
```

### 基础配置

| 配置项 | 说明 |
| --- | --- |
| `database_path` | SQLite 文件，默认 `./data/grok-register.sqlite3` |
| `email_provider` | `duckmail` / `yyds` / `cloudflare` / `cloudmail` / `outlook` |
| `register_count` | 本批次注册数量 |
| `enable_nsfw` | 注册后是否尝试开启 NSFW |
| `sso_risk_gate_enabled` | 入库前是否检查 grok.com `botFlagSource` / `policy=deny`，默认 `true` |
| `sso_risk_rejected_file` | 被风控隔离的 SSO 记录文件，默认 `./sso_risk_rejected.txt` |
| `proxy_mode` | `auto` / `direct` / `single` / `pool` |

## 依赖健康检查

| 入口 | 回答的问题 |
| --- | --- |
| `GET /health` | Web 服务能否响应？ |
| `check` | 本地依赖与配置是否就绪？ |
| `check --connectivity` | 浏览器和已配置的服务能否按检查项连接？ |

服务可达不代表任务一定能完成。若 WebUI 返回 409，请等当前任务或维护操作结束。

所有必需依赖检查通过时，命令退出码为 `0`；存在必需依赖错误时，退出码为 `1`。

### GUI 和 WebUI

- GUI：点击“静态依赖检查”或“联网依赖检查”。
- WebUI：在总览页展开“检查”，选择“静态检查”或“联网检查”。

### 状态含义

每项检查返回 `OK`、`WARN` 或 `ERROR`，并标记该依赖是必需还是可选。

- 必需依赖出现 `ERROR` 时，整体结果变为 `Needs attention`。
- 可选依赖出现 `WARN` 不会阻断整体 `Ready`。CPA 和 Grok2API 属于可选后处理集成。
健康报告不会输出邮箱密码、Refresh Token、API Key、代理凭据或访问令牌。

## 数据保存与恢复

先核对数据库，再查看派生文件。下图只描述普通账号结果，风控隔离走独立路径。

```mermaid
flowchart TD
    A["普通结果"] --> B{"SQLite 提交成功？"}
    B -->|是| C["记录已保存"]
    C --> D["检查 TXT 导出结果"]
    B -->|否| E{"普通 pending 已写入？"}
    E -->|是| F["备份队列后恢复 TXT"]
    E -->|否| G["保留日志，排查写入故障"]
```

### 先判断哪一步失败

| 现象 | 应对 |
| --- | --- |
| SQLite 已提交，旧版 TXT 写入失败 | 账号已保存。核对数据库记录和导出目录权限，无需重复注册 |
| 主保存失败，普通 pending 写入成功 | 先备份队列。下方命令恢复的是 TXT，后续导入由旧文件扫描完成 |
| 主保存和队列都失败 | 停止下游发布。检查磁盘空间、写权限与任务日志，不能恢复从未入队的记录 |
| 隔离文件写入失败 | 保留独立的 risk pending，切勿混入普通队列 |
| CPA 或 Grok2API 警告 | 单独查看集成结果，不会撤销已提交的账号 |

> 明确命中风控时，结果进入隔离路径并跳过下游集成。请求失败或缺少风控字段时，程序可能记录诊断后继续保存。仅凭记录已保存，无法断定筛查成功。

### 文件位置

[SQLite 存储](docs/storage.zh.md) 是主记录。默认路径为 `./data/grok-register.sqlite3`，注册诊断截图放在数据库旁的 `diagnostics/registration/`。Docker 的卷路径见[部署文档](docs/docker.md)。

### 恢复前确认

- 普通队列：先备份 `accounts_*.txt.pending.jsonl`，再按[恢复说明](docs/results.md)处理。
- 隔离队列：`<sso_risk_rejected_file>.pending.jsonl` 不能使用普通 `retry-pending`。
- 输出目录、配置卷、数据库和截图可能含有凭据，提交 Issue 时请只提供脱敏片段。

## Docker 运维

### 持久化数据

Compose 创建两个命名卷：

| 卷 | 内容 |
| --- | --- |
| `grok-register-config` | `config.json` |
| `grok-register-data` | SQLite 数据库、账号 TXT/pending、邮箱凭据、Outlook 邮箱池、风控隔离文件、代理状态、Token、CPA 凭据和浏览器截图 |

容器重建或执行 `docker compose down` 不会删除数据卷。

**不要执行 `docker compose down -v`，除非确实要删除全部持久化数据。**

### 查看状态与备份

```bash
docker compose ps
docker compose logs --tail=50 app
docker compose exec app test -r /app/config/config.json
```

最后一条命令只检查文件是否可读，成功时通常没有输出。备份前停止所有写入，保留同一时点的数据库和 WAL。完整步骤见 [Docker 备份与恢复](docs/docker.md)。

## WebUI 访问控制

WebUI 默认保持仅本机使用，不要求登录。需要把 WebUI 放到反向代理后面供受控设备访问时，可以启用单管理员登录。

### 配置项

| 变量 | 说明 |
| --- | --- |
| `GROK_REGISTER_AUTH_USERNAME` | 管理员用户名，默认 `admin` |
| `GROK_REGISTER_AUTH_PASSWORD` | 登录密码；设置后启用鉴权 |
| `GROK_REGISTER_SESSION_SECRET` | 会话签名密钥，启用鉴权时必填，至少 16 字节 |
| `GROK_REGISTER_SESSION_TTL_SECONDS` | 会话有效期，默认 `43200` 秒；限制在 5 分钟到 7 天之间 |
| `GROK_REGISTER_ALLOWED_HOSTS` | 允许的 Host，逗号分隔；填写明确域名或 IP，不要包含协议 |

反向代理需保留 Host 并正确传递 HTTPS 协议。请先阅读 [WebUI 登录鉴权](docs/webui-auth.md)，不要将控制台直接暴露到公网。

### 部署后检查

1. 在新浏览器会话打开首页。启用登录后，应先显示登录页。仅检查 `/health` 无法验证登录是否生效。
2. 登录后确认可以读取配置。若返回 403，核对浏览器地址、代理传递的 Host 与协议。
3. 退出登录并刷新页面。服务重启也会使旧会话失效。

Compose 使用上面的环境变量，修改后从仓库根目录执行 `docker compose up -d`。见 [Docker 部署](docs/docker.md)。请勿提交密码、会话密钥或内部主机名。

## 故障排查

### 控制台打不开

1. 先确认服务进程是否仍在运行。Docker 用户可查看 `docker compose ps` 和 `docker compose logs --tail=50 app`。
2. 用浏览器访问 [本机健康端点](http://127.0.0.1:8092/health)。返回 `{"ok":true}` 只表示 API 有响应。
3. 如果首页返回 503 并提示缺少构建文件，按[前端指南](frontend/README.zh.md)重新构建。如果提示鉴权配置错误，检查[登录设置](docs/webui-auth.md)。
4. 页面可用后再运行[静态检查](docs/health-check.md)。反馈问题时附上系统、版本、入口和已脱敏错误，勿上传数据库、配置、Cookie 或完整日志。

### 数据库切换后显示 409

重新加载账号列表，核对当前数据库和所选记录。不要直接重放旧的删除请求。若冲突来自邮箱文件编辑器，先保留未保存内容，再重新加载最新版本。见[存储说明](docs/storage.zh.md)。

### 首页与健康检查结果不一致

```mermaid
flowchart TD
    A["首页打不开"] --> B{"健康端点有响应？"}
    B -->|否| C["检查进程和端口"]
    B -->|是| D["读取首页错误信息"]
    D --> E["缺少构建产物，检查 dist"]
    D --> F["鉴权配置错误，检查环境变量"]
```

本地开发时，5173 由 Vite 提供，8092 由 FastAPI 提供。修改 React 源码后，8092 仍使用上次构建的文件。

## 项目结构

```mermaid
flowchart TD
    A["GUI / CLI"] --> B["grok_register_ttk.py"]
    C["React WebUI"] --> D["web/server.py"]
    D --> B
    B --> E["app_config.py"]
    B --> F["registration_flow.py"]
    F --> G["storage/account_service.py"]
    G --> H["SQLite"]
    G --> I["TXT"]
```

### 从哪里开始读代码

| 变更范围 | 入口与约束 |
| --- | --- |
| 配置 | [app_config.py](app_config.py) 将结构校验与运行前校验分开。增删字段时同步模板与界面 |
| 操作入口 | [GUI 与 CLI](grok_register_ttk.py) 和 [Web API](web/server.py) 共用任务逻辑。WebUI 在 [App.tsx](frontend/src/app/App.tsx) 管理页面与状态 |
| 浏览器与任务 | [流程](registration_flow.py) 判定阶段和结果，[并发协调](registration_parallel.py) 管理工作线程。提交结果不确定时保留诊断 |
| 数据 | [持久化](storage/account_service.py) 先写 SQLite，再导出 TXT。[历史导入](storage/legacy_import.py) 负责旧文件，迁移见 [database.py](storage/database.py) |
| 访问边界 | [会话](web/auth.py) 与 [请求校验](web/server.py) 配合使用。修改接口时同步 [前端类型](frontend/src/lib/api.ts) |

### 提交前检查

从仓库根目录，在已激活的 Python 虚拟环境执行：

```bash
python -m pip install -r requirements-web.txt pytest
python -m pytest -q tests/test_documentation_contracts.py
python -m pytest -q
```

[CI](.github/workflows/tests.yml) 覆盖 Python 3.9、3.13、前端构建、跨浏览器检查和 Docker。Linux 无显示器时，GUI 布局测试使用 Xvfb。前端命令见[开发说明](frontend/README.zh.md)。测试使用隔离数据，提交前检查差异中是否含真实凭据、个人数据或截图。

## AI Agent 协作指南

把任务、相关文件和验收条件一起交给 Agent。先确认当前分支和本地改动，再按下表选择最小阅读范围。

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
```

### 按任务定位源码与测试

| 任务 | 从这里读起 | 验证入口 |
| --- | --- | --- |
| 文档与示例 | [config.example.json](config.example.json) | [test_documentation_contracts.py](tests/test_documentation_contracts.py) |
| 配置默认值 | [DEFAULT_CONFIG](app_config.py) | [test_storage_config.py](tests/test_storage_config.py) |
| 健康检查 | [run_health_checks](preflight.py) | [test_preflight.py](tests/test_preflight.py) |
| 首页布局 | [OverviewPage](frontend/src/app/WorkspaceViews.tsx) · [CSS](frontend/src/styles.css) | [contracts.test.mjs](frontend/tests/contracts.test.mjs) |
| 登录与会话 | [auth.py](web/auth.py) · [server.py](web/server.py) | [test_web_auth.py](tests/test_web_auth.py) |
| 数据库迁移 | [Database](storage/database.py) | [test_database.py](tests/test_database.py) |
| 旧文件导入 | [legacy_import.py](storage/legacy_import.py) | [test_legacy_import.py](tests/test_legacy_import.py) |
| 普通队列恢复 | [retry_pending_file](account_outputs.py) | [test_pending_recovery.py](tests/test_pending_recovery.py) |

### 只验证本次变更

以下命令从仓库根目录执行。先按上节安装开发依赖，再选择与本次修改对应的命令。

```bash
# 文档与配置示例
python -m unittest tests.test_documentation_contracts

# 数据保存和恢复
python -m unittest tests.test_database tests.test_account_service tests.test_pending_recovery
```

前端改动还需安装 npm 依赖，并在 `frontend` 目录中检查类型、组件约定及构建结果。

```bash
cd frontend
npm install
npm test
npm run build
cd ..
```

### 可复制的任务模板

```text
目标：修复 [可复现的现象]，预期行为是 [可观察的结果]。
范围：从 [入口文件或函数] 和 [对应测试] 开始，追踪实际调用关系。
复现：使用临时目录和合成数据，先确认问题能否复现。
修改：保留无关改动，避免读取真实配置、凭据或账号数据。
验收：运行 [测试命令]，检查 [边界情况]。涉及界面时检查桌面与手机布局。
交付：列出修改文件、原因、测试结果和未验证项。
```

### 示例任务：修正文档中的配置默认值

1. 在 `app_config.py` 查找字段，并对照完整模板和 Docker 模板。
2. 区分程序默认值、容器覆盖值和用户自定义值。
3. 只修改有误的内容，同步中英文 README 与相关专题页。
4. 运行文档测试，检查相对链接和示例。报告实际执行的命令。

## 专题文档

| 主题 | 文档 |
| --- | --- |
| 配置 | [字段、邮箱和可选集成](docs/configuration.md) · [代理池](docs/proxy-pool.md) · [AdsPower 实验性集成](docs/adspower-cli.md) |
| 部署与访问 | [Docker](docs/docker.md) · [WebUI 登录与反向代理](docs/webui-auth.md) |
| 数据与恢复 | [保存结果与 pending](docs/results.md) · [SQLite](docs/storage.zh.md) · [重新认证](docs/reauthentication.md) |
| 排查与反馈 | [健康检查](docs/health-check.md) · [常见问题](docs/troubleshooting.md) · [提交已脱敏的 Issue](https://github.com/AaronL725/grok-register/issues) |
| 参与开发 | [模块与测试](docs/development.md) · [前端开发](frontend/README.zh.md) |

## License

[MIT](LICENSE).

## Acknowledgments

Thanks to [linux.do](https://linux.do) — a vibrant tech community where this project is shared and discussed.

## Star History

<a href="https://www.star-history.com/?repos=AaronL725%2Fgrok-register&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=AaronL725/grok-register&type=date&theme=dark&legend=top-left&sealed_token=VULsKQIgBogi6zyY1L6IOYiMLw4H0evK6wIsKCUK3xC92v3ghjcba4-Ls0iH4o8tQPw-GCBrMvouvn5Vf-rpFK08_Djz8fAy2ABgtDO1piH286QhqUHJS1qlVi19tpWDKv_5h3I1-l2T9q4OPDkpKLdE2NYkmmgUPtvzFmisyzI36efqn_3vL06Wg-Qd" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=AaronL725/grok-register&type=date&legend=top-left&sealed_token=VULsKQIgBogi6zyY1L6IOYiMLw4H0evK6wIsKCUK3xC92v3ghjcba4-Ls0iH4o8tQPw-GCBrMvouvn5Vf-rpFK08_Djz8fAy2ABgtDO1piH286QhqUHJS1qlVi19tpWDKv_5h3I1-l2T9q4OPDkpKLdE2NYkmmgUPtvzFmisyzI36efqn_3vL06Wg-Qd" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=AaronL725/grok-register&type=date&legend=top-left&sealed_token=VULsKQIgBogi6zyY1L6IOYiMLw4H0evK6wIsKCUK3xC92v3ghjcba4-Ls0iH4o8tQPw-GCBrMvouvn5Vf-rpFK08_Djz8fAy2ABgtDO1piH286QhqUHJS1qlVi19tpWDKv_5h3I1-l2T9q4OPDkpKLdE2NYkmmgUPtvzFmisyzI36efqn_3vL06Wg-Qd" />
 </picture>
</a>
