# AdsPower CLI 可选独立集成（实验性）

[项目首页](../README.md) · [English](adspower-cli.en.md)

> [!WARNING]
> 此集成默认关闭。已有实机记录显示独立 CLI 的 HTTP 接口未强制逐请求鉴权，请勿对外开放。WebUI 登录只保护项目自身的界面与 API。

下方按功能说明支持范围。历史验证记录集中在文末，结论仅适用于记录中的版本与环境。

该功能提供本地诊断、显式确认后的 CLI 安装与启停、既有环境目录查询、人工自有页面验收，以及可选的批量注册指纹环境租约调度。默认关闭，默认 Docker 镜像不增加任何依赖。

在 WebUI 配置中心的 AdsPower CLI 区域保存配置后，可以手动刷新本地诊断。检查服务端 PATH 或专用安装目录中是否存在官方 CLI，以及环境变量 `ADS_API_KEY` 是否非空。不会返回密钥或可执行文件路径。密钥不要写入 JSON 或提交 GitHub。即使两项都存在，状态仍是“运行时连接未验证”。

- `adspower_enabled`：默认 false，启用独立诊断与人工管理入口。
- `adspower_profile_limit`：默认 1，可人工选定的既有环境数量上限；不表示真实会员配额。
- `adspower_account_quota`：默认 null，未核实的会员容量；若人工核实，管理上限不得超过该值。
- `adspower_profile_ids`：默认空字符串，手动输入的既有环境 ID（逗号分隔）；只有保存后才允许自有页面测试。
- `adspower_managed_cli_registration`：默认 false；显式允许批量注册租用并轮转已选环境。

官方运行时由管理员在独立环境中维护，参见 [官方文档](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD)。不要将运行时管理接口暴露到互联网。

## 当前实机验收状态（2026-12-09）

**已通过真实账号与真实浏览器测试**：[手动运行 #48128897492](https://github.com/AaronL725/grok-register/actions/runs/48128897492) 在 GitHub-hosted Ubuntu 24.04 上确认官方 CLI 2.1.7 查询已有环境、启动选定 Chrome 157 环境、经 CDP 操作自有 `data:` 页面、关闭环境；本项目的持久会话启动/查询/关闭也通过。独立 `live-container` Job 在非 root Debian 同用户镜像内完成 CLI 安装、官方内核安装、实际 CDP 页面操作、持久会话管理及清理，结果为 **PASS**。这些是实机操作，不是 Mock。

**尚未满足的安全条件**：同一次运行中，原始 HTTP Local API 对无 Key、错误 Key 和正确 Key 都接受只读请求，严格负向校验报告 `authentication_not_enforced`，因此整项 Workflow 显示失败。这是供应商独立运行时的**逐请求鉴权未生效**，不能把已验证的本地进程归属当作供应商 HTTP 身份验证。供应商尚未提供可确认的独立 CLI 安全校验开关；仅可信单租户、同用户、未公开端口的 Linux 环境可使用已验证的项目管理模式，不能把未经鉴权的 HTTP 接口暴露出去。

**仍未包含的验收**：使用真实 AdsPower 环境完成一次第三方注册的实机端到端测试。普通 PR CI 不读取真实凭证，不会替代以上安全限制。

## 批量注册与指纹环境调度

批量注册集成必须显式保存以下配置，并先在环境变量中提供 `ADS_API_KEY`、启动项目托管的官方 CLI：

```json
{
  "adspower_enabled": true,
  "adspower_managed_cli_registration": true,
  "adspower_profile_ids": "EXISTING_ID_1,EXISTING_ID_2",
  "adspower_profile_limit": 2,
  "adspower_active_limit": 2,
  "proxy_mode": "direct"
}
```

以上 ID 是占位符。结构校验不验证环境是否存在。

运行语义：

- 每个账号尝试从已选环境池租用一个环境；池内按轮转顺序选择，同一个环境不会同时被两个 worker 使用。
- `adspower_active_limit` 限制同时运行的注册环境数。worker 多于可用环境时会等待，不会接管或关闭外部已打开的环境。
- 账号尝试结束后通过受验证的官方 CLI 关闭该项目租用的环境，并在开始和结束时清理 `accounts.x.ai`、`auth.x.ai`、`grok.com` 的站点状态；**绝不删除既有环境，也不修改指纹参数**。
- 清理结果无法确认时任务 fail-closed 并保留持久所有权记录，不用“已关闭”结果覆盖未知状态。
- 仅启用注册模式时，WebUI 可以列出并关闭本项目启动的遗留环境，但不能手动启动新的环境。
- 已选环境少于账号数时会按池顺序复用环境，但不会重新生成指纹；本集成只做调度，不做指纹伪造或身份轮换。
- 批量启动前会验证 Linux `/proc` 所有权、专用 CLI、运行时凭据和已选环境。macOS/Windows 桌面运行时不能满足该所有权模型。
- `proxy_mode` 必须为 `direct`。浏览器网络由 AdsPower 环境自身管理，项目不读取或复制供应商代理凭据；邮箱、SSO 风控、CPA 等应用侧 HTTP 也必须保持直连。若环境自身配置了代理，应用侧仍直连，这是需要单独评估的网络边界。

## CI 验收范围

独立的 AdsPower diagnostics contract 工作流包含本地诊断契约测试，以及隔离的 Linux AMD64 / Node.js 22 npm 软件包安装检查。后者仅解析官方 npm latest 标签，安装此次解析的确切版本（禁用生命周期脚本），验证包版本和入口文件；独立的安装器端到端 Job 也会在无密钥环境执行一次 `status`，但不启动真实服务，不读取真实凭证，也不将软件包复制至项目镜像。常规 Tests 工作流覆盖 API、配置校验、React 契约与 Docker 默认关闭路径。上述检查通过证明对应软件包可安装、CLI 的离线 `status` 可执行且本地诊断契约有效，不等于浏览器内核、运行时初始化、独立容器兼容性或真实连接通过。在本机运行的 WebUI 中启用并保存配置后，可查询 npm 官方最新稳定版，明确点击确认才会安装。此操作需要服务端预先安装 Node.js/npm，且仅支持 Linux AMD64 本机直接访问；默认 Docker 容器缺少 Node.js，因此不会自动安装。安装到当前服务用户的 ~/.local/share/grok-register/adspower-cli，按版本隔离，成功后原子切换 active 链接；安装器本身不会提权、启动浏览器或调度环境。注册调度只在上述显式开关保存并开始注册任务后运行。远程代理 WebUI 禁止此安装入口。既有环境的只读目录、自有页面操作与项目持久会话已通过 #48128897492 真实账号验收；供应商原始 HTTP 逐请求鉴权仍失败。

## 独立运行时和人工环境管理（实验）

管理员先在服务同一网络命名空间内独立启动官方 CLI（例如官方的 `ads start`），仅供自有或已授权网页使用。配置 `ADS_API_KEY` 与可选 `ADS_LOCAL_API_PORT`（默认 50325）。本项目只访问 `127.0.0.1`，不会通过代理传输密钥。禁用功能时不访问供应商服务。

WebUI 可刷新 `/status` 和实际既有环境目录；保存 `adspower_profile_ids`（逗号分隔、必须是真实 ID、数量不超过管理上限）后，明确点击可运行单个环境的自有 data: HTML 页面验证。测试只在该环境未打开时执行，始终互斥，结束关闭本轮打开的环境。此操作会启动浏览器并可能使用会员额度，请在确认官方内核已安装且环境可用后执行。不会创建、删除、刷新指纹、轮换代理、自动分配到注册 Worker 或打开第三方注册网页。页面调度状态只在当前 Python 进程中有效；多 Web Worker/跨服务器并行需要独立的协调器，不在本实验范围内。

供应商 Local API 返回完整环境配置可能包含敏感字段；项目 API 只输出 ID、名称和组名称。真实连接、内核及会员权限必须在真实环境人工验收，Mock CI 不代表已通过。

## 独立 CLI 的显式启动与停止

本机 WebUI 可以在用户确认后启动或停止已安装的 CLI。CLI 使用独立、权限为 0700 的运行时 HOME，使供应商 PID 文件与其他安装隔离；API Key 不放在命令行中，也不会从 WebUI 返回。CLI 运行时可能按官方逻辑写入凭证文件、检查软件更新、下载内核，应在独立服务用户或隔离容器中运行。启动和停止之后会二次检查 CLI 状态，不能仅以进程退出码判定已成功。当前测试程序使用单一 Python 后端 Worker，内存互斥锁不是跨进程调度器。

## 独立容器研究环境

提供可选的 `compose.adspower.yaml`：仅在明确使用 `-f compose.yaml -f compose.adspower.yaml --profile adspower` 时创建官方 `adspower/adspower-cli:latest` 侧车容器。通过共享网络命名空间使两个容器都使用 `127.0.0.1:50325`，不公开 AdsPower 管理端口、不挂载 Docker Socket，不修改默认 Docker 构建。使用前在运行环境配置 `ADS_API_KEY`（不要提交到 GitHub）：

```bash
ADS_API_KEY='YOUR_KEY' docker compose -f compose.yaml -f compose.adspower.yaml --profile adspower config --quiet
```

上述命令仅校验配置，不启动或消费会员额度。真实运行时需另外执行 `up`，此处尚未经过官方容器实机验收。Docker Compose 环境变量对拥有 Docker 管理权限者可见，因此只用于可信主机。侧车模式依赖官方镜像运行环境，WebUI 中本机直接安装/启停入口不适用于跨容器管理；服务侧可通过共享回环网络进行只读状态和环境查询。

## 不通过 WebUI 的容器内验收

可使用 `python -m scripts.adspower_study status` 检查已启动的 Local API，使用 `python -m scripts.adspower_study list` 查询脱敏的既有环境目录。保存 `adspower_profile_ids` 后，可通过 `python -m scripts.adspower_study smoke 环境ID --confirm` 人工发起仅面向自有 data: 页面的一次浏览器测试。容器研究环境可使用 `docker compose -f compose.yaml -f compose.adspower.yaml --profile adspower exec app python -m scripts.adspower_study list`。这些命令在真实授权账号上可能消费 API 额度，普通 CI 不执行。

另提供仅手动触发的 `adspower-live-acceptance.yml`，用于官方 CLI 启动及真实账号环境列表的只读验收。它需要仓库 GitHub Environment `adspower-acceptance` 中的密钥 `ADS_API_KEY`，且必须由持有许可的账号管理员主动触发。该工作流只输出固定的脱敏测试结论，不保存或发布环境内容。GitHub 的 `workflow_dispatch` 需要工作流先在默认分支存在；PR 期间不应把真实密钥注入 PR CI。离线测试通过不代表真实账号验收完成。

## GitHub Actions 安全实机验收（需管理员手动触发）

公开仓库已有 [AdsPower live runtime acceptance](https://github.com/AaronL725/grok-register/actions/workflows/adspower-live-acceptance.yml)，但它不是自动运行的无密钥 CI；真实授权测试必须由仓库管理员手动发起。配置步骤：

1. 进入仓库 **Settings → Environments**，创建或打开 `adspower-acceptance`，在 **Environment secrets** 中添加 `ADS_API_KEY`。不要把真实 Key 放入 workflow YAML、代码、PR、Issue、工作流输入或命令行；GitHub 插件不支持代为设置 Secrets。
2. 进入 **Actions → AdsPower live runtime acceptance (manual only) → Run workflow**，选择 `main` 并勾选 `authorized`。仅 `main` 分支可运行带密钥的 Job；普通 PR CI 不接触这个密钥。
3. 工作流在 GitHub-hosted Ubuntu 24.04 / Node.js 22 上固定安装官方 npm CLI `2.1.7`，隔离 `HOME`，启动 CLI，验证运行时状态，并对同一个回环只读环境目录 API 执行「无认证头、随机错误 Key、有效 Key」三项对照。前两者必须被明确拒绝，后一项必须返回结构正确的 `code: 0`，否则工作流标记失败。不记录或输出环境列表、Key 或原始供应商日志。
4. 结束时使用官方 `ads stop` 清理，删除隔离运行目录。测试结果仅证明该 Linux Runner 的本地接口是否**强制**校验凭证，并不能证明云端认证原因、浏览器内核安装、CDP、自有页面连接或完整注册流程已通过。失败时先区分启动失败、接口不可达和安全校验失效，不关闭认证检查。

**风险边界**：工作流会在第三方托管的临时 GitHub Runner 上执行供应商 CLI，CLI 自身可能暂时把 Key 明文写入运行目录；不能保证供应商不接收、记录或保留凭证。测试应使用可重置的 Key，并在完成后撤销/轮换该 Key，删除 GitHub Environment 中不再使用的 Secret。仅承诺仓库代码和本项目日志不包含明文，不承诺把 Key 提交到公开 Git 历史后再删除就能消除泄露风险。

## 独立 CLI 既有环境只读目录（显式选择，默认关闭）

[最新 GitHub Actions 测试](https://github.com/AaronL725/grok-register/actions/runs/48108198890) 已确认：独立 CLI 成功启动后，Local API 对缺失、错误和正确 Authorization 的三次只读查询均返回成功。而另一项[无真实 Key 的启动对照实验](https://github.com/AaronL725/grok-register/actions/runs/48109113970)显示，全零测试 Key 会令 CLI 启动以退出码 1 结束，未能确认运行服务。这属于**两个不同的认证层级**，后者还不足以证实供应商返回了具体云端认证错误。

为支持官方独立 CLI 的使用方式，项目新增默认关闭的 `adspower_managed_cli_readonly` 选项。管理员主动开启后，既有环境目录通过官方 `ads get-browser-list` 只读命令查询，不再要求该单独模式的 HTTP Local API 必须支持逐请求认证。启用前必须确认：当前为 Linux 同一系统用户、项目私有 0700 且非符号链接的运行时目录、PID 对应本项目安装目录中的供应商 Node 子进程、运行时状态正常、供应商启动凭证与服务端配置一致。任一证据不成立立即拒绝，不能自动退回不受保护的 HTTP 查询。返回 WebUI 的内容仅保留环境 ID、名称和分组，任何 Cookie、代理信息、凭证、原始 CLI 输出均不得外泄。

**注意安全边界**：这种模式是**可信本机进程调用**，不等价于桌面 App 的逐请求 API Key 验证。只能用于可信独占 Linux 主机，不能允许不受信任的本机程序访问供应商 Local API，不应公开其端口；未核实的 Docker Sidecar 和其他机器的独立进程不适用。原本的严格 HTTP 验证模式保持默认不变，浏览器启动与自有页面测试仍采用原有安全检查。本选项不接入第三方注册或环境轮换，且当前还没有在你的实际服务器上完成该模式验收。

使用：在 WebUI 开启 `adspower_enabled` 并保存，按原有按钮安装、启动项目托管的 CLI，然后开启 `adspower_managed_cli_readonly`，保存并点击「检查运行时与既有环境」。出现 `managed_cli_local_process` 只代表验证了本地进程归属，不代表云端授权或逐请求认证。

手动 GitHub Actions 验收现在还会单独运行官方 `ads get-browser-list` 命令，仅检查输出是否包含结构正确的环境目录数据，然后再执行原有严格 HTTP 凭证对照。原始目录结果只保存在临时 Runner，测试结束时清理，不上传、不显示。官方 CLI 只读目录成功与 HTTP 逐请求认证成功是不同的判断；前者不能覆盖后者的失败结果。


## 本机环境会话管理（可选，独立于注册）

从 2026-12-09 起，可通过本机 WebUI 对**已手动选定、已经存在**的 AdsPower 环境进行持续启停，不再只有一次性自有页面冒烟测试。启用 `adspower_enabled` 和 `adspower_managed_cli_sessions`，在 `adspower_profile_ids` 中填写允许操作的环境 ID，并设置 `adspower_active_limit`（默认 1，不得高于 `adspower_profile_limit`）。保存后，启动项目专用 CLI，点击「刷新会话」，即可人工逐个「启动此环境」或「关闭此环境」。

该管理器使用官方 `get-browser-active` / `open-browser` / `close-browser`，启动时验证本机的 CLI 进程、同一用户、隔离目录与启动凭证匹配，并验证返回的 CDP 地址仅在回环地址上。它维护 `~/.local/share/grok-register/adspower-runtime/managed-profiles.json`（权限 0600），只会关闭由**本项目明确启动**的环境，不接管已被其他程序打开的环境，也不会把 CDP WebSocket、密钥或浏览器内容返回前端。状态文件使用原子更新，跨 WebUI Worker 的操作使用本机文件锁串行化；运行时 PID 变化时，只会在旧记录中所有环境均被核实关闭后重新建立归属。CLI 运行时停止前，必须先关闭本项目启动的环境。此操作为真实浏览器进程的启动和关闭，可能消耗会员资源。

**安全边界：**官方独立 CLI 的原始 HTTP Local API 在 [Actions #48116392058](https://github.com/AaronL725/grok-register/actions/runs/48116392058) 中对无 Key/假 Key 请求同样返回成功，项目**未**绕过或关闭原有的严格逐请求认证检查。本功能仅信任同机验证过的私有 CLI 子进程，且 WebUI 的写入口限于本机同源请求；不能把供应商 Local API 或 CDP 端口暴露到公网或其他不可信进程。该模式不会自动分配到注册 Worker，不会自动轮换环境，也不执行第三方网站操作。已证明实际 Chrome 157/CDP 自有页面操作可行，但此新「持续会话」路径需要后续在目标机器上进行独立的 UI 实机操作验证。


### 供本机 Python 程序复用的受控浏览器上下文

项目还提供 `adspower_runtime_process.temporary_managed_browser(profile_id, config)` 上下文管理器。它在已验证的私有 CLI 中打开一个已保存环境，向调用者提供真实的 `DrissionPage.Chromium` 对象，并在退出上下文时关闭该环境、检查 `Inactive`。调用者须自行限制页面操作范围和权限；上下文运行期间会独占项目 CLI 的本机生命周期锁。WebUI 仍只提供明确的自有页面测试，不提供任意目标站点自动化。此 Python API 与长期手动开启的环境是互斥的：它不会接管一个已经打开的环境。


### CLI 项目会话的真实验收

手动运行 `AdsPower live runtime acceptance (manual only)` 时，现可额外勾选 **run_project_sessions**。它会在 GitHub 私有 Environment Secrets 指定的同一个授权测试环境上，调用本项目的 `start_managed_profile`、`list_managed_sessions`、`stop_managed_profile`，严格检查进程归属、私有状态记录、实际 Active/Inactive 变化与清理结果。该验收与一次性 `run_owned_browser_smoke` 独立，且不暴露环境 ID、浏览器内容或密钥。使用与官方 npm CLI 相同的二进制与 runtime HOME，但通过测试脚本明确映射全局 npm 安装路径；它不会安装或测试项目的自动安装器。

在真实验收成功之前，不应把长期 WebUI 会话管理标记为“实机验收通过”。即使项目会话验收通过，独立 Runtime 原始 HTTP Local API 的无 Key/假 Key 请求仍必须被严格检查；当前供应商端的未鉴权行为不能由项目冒充已经修复。

项目的短时 `temporary_managed_browser` 上下文与手动会话共用同一个跨进程锁和持久化管理记录。若供应商启动命令超时而关闭失败，会保留本机管理记录，以便管理员在恢复 CLI 后关闭仍然活动的选定环境。该上下文在退出前独占跨进程会话锁，适合短时自有页面任务；不要用于长期任务或假设可在运行期间同时由另一进程操作其他环境。


### 通过 SSH 安全访问 VPS 上的本机 WebUI

AdsPower 环境启停是高权限操作，WebUI 写接口仅允许服务器本机的回环请求，不能通过未经认证的公开反向代理开放。若 CLI 部署在远程 VPS，在自己的电脑上建立 SSH 本地端口转发（将 `your-vps` 替换为实际 SSH 目标）：

```bash
ssh -N -L 8092:127.0.0.1:8092 your-vps
```

随后在本地打开 `http://127.0.0.1:8092`。服务器保持 `python -m web.server` 的默认 `127.0.0.1:8092` 监听即可。SSH 隧道让远程操作仍通过服务器的本机 WebUI 入口，不必暴露 AdsPower Local API、CDP 或 WebUI 到公网。请使用受信任的 SSH 账户及设备；本项目不会自动配置服务器防火墙或 SSH。


## 可选的同用户 Docker 部署（Linux AMD64）

原 `compose.adspower.yaml` Sidecar 使用独立容器 PID、文件系统和默认 root 用户，无法满足本项目 `_verified_managed_cli()` 对**同一系统用户、私有 CLI 目录和真实 Node 子进程**的归属核验。加之独立 CLI 原始 HTTP Local API 在真实验收中未强制 Bearer Key，**不建议把旧 Sidecar 作为可信的环境管理路径**。

新增 `compose.adspower-managed.yaml`：通过 Dockerfile 的可选 `adspower-runtime` 阶段，在既有 WebUI 镜像内仅额外提供 Node.js 22 和 npm（**不**在构建时安装/发布 AdsPower 运行时或浏览器内核）。应用及官方 CLI 均由 UID 10001 的 `grok` 用户运行；CLI 安装目录和运行时目录放在独立的私有持久卷中。默认 `docker build .` 仍然构建不含 Node/AdsPower 的普通镜像。

管理员在支持 Docker host networking 的受信任 **Linux AMD64 VPS** 上设置 `ADS_API_KEY` 环境变量后，可以执行：

```bash
docker compose -f compose.yaml -f compose.adspower-managed.yaml up --detach --build
```

可选 `ADSPOWER_CLI_API_PORT` 指定 CLI Local API 端口（默认为 50325，必须为 1024–65535），避免与同一 VPS 的其他服务冲突。然后通过前述 SSH 隧道访问本机 `127.0.0.1:8092`，在 WebUI 显式启用 AdsPower 选项、确认安装官方 CLI、启动运行时、安装匹配的 Chrome 内核，并操作已保存的环境。不要把 API Key 写入仓库的 JSON 文件。普通 `compose.yaml` 默认路径不变。

**安全限制：**为了让 WebUI 接收真实的 `127.0.0.1` 来源而无需放宽高权限动作校验，本可选配置使用 `network_mode: host`、清除端口映射，并强制 Uvicorn 监听 `127.0.0.1:8092`。这意味着容器共享 VPS 的**整个主机网络命名空间**；供应商未强制鉴权的 CLI Local API 同样位于主机回环地址，可被同机其他本地进程访问。**仅能用于所有本机账号和容器均可信的受控 VPS**；不适合多租户主机，也不是对供应商鉴权漏洞的修复。切勿同时加载新旧两份 AdsPower Compose 文件。Chrome 内核在此 Debian 容器内能否实际启动，仍须在真实授权环境另行验收；CI 仅验证可构建、同用户身份、Node/npm 和本机管理入口。


### 同用户 Docker 镜像的真实浏览器验收

手动 GitHub Actions `AdsPower live runtime acceptance (manual only)` 现在新增 `run_container_smoke`（默认关闭）。仅当管理员显式勾选 `authorized` 与此选项，并填写选定既有环境所需的 `kernel_version`（例如 157）时，它才使用私有的 `ADS_API_KEY` 和 `ADS_ACCEPTANCE_PROFILE_ID` Environment Secrets，在 GitHub Ubuntu 临时 Runner 上构建可选 `adspower-runtime` 镜像并启动一个非 root 容器。

该容器会**在运行期间**通过项目安装器安装固定版本官方 CLI 2.1.7，启动专用 CLI，安装并确认官方 Chrome 内核，通过真实 DrissionPage/CDP 操作自编写的 `data:` 页面，然后验证持久会话管理的启动、查询、关闭，并停止 CLI。整个过程不打开第三方注册页面、不公开凭证、环境 ID 或 CDP 地址，且不把下载的内核重新分发到镜像。

**验收状态以单独的 `live-container` Job 输出为准**：#48128897492 的该 Job 已真实通过官方 CLI 2.1.7、Chrome 157 内核、CDP、自有页面与项目管理会话；供应商原始 HTTP 逐请求鉴权仍未通过，不能混为一谈。


### 2026-12-09 实机验收脚本修复

[手动工作流 #48126780327](https://github.com/AaronL725/grok-register/actions/runs/48126780327) 再次证明 Ubuntu 下官方 CLI 目录查询及真实自有页面/CDP 浏览器操作成功；但本项目新加入的会话验收、Docker 实机验收分别因为 `ModuleNotFoundError: adspower_runtime_process` 和 `ModuleNotFoundError: adspower_installer` 在实际执行前中止。根因是 `python scripts/xxx.py` 在直接执行子目录脚本时不会自动添加项目根目录到 `sys.path`。工作流现改为 `python -m scripts.xxx`，并在接触账号 Secret 前单独执行不调用厂商服务的导入预检；常规 CI 增加真正的子进程入口测试。

**同一已有环境的访问顺序**：原生 Linux `live-readonly` 必须先完成，Docker `live-container` 才启动，避免两台 Runner 同时抢占相同的浏览器环境。由于已知严格 HTTP 认证负向校验仍可能失败，Docker Job 在原生 Job 标记失败但已结束时仍会运行；取消整项工作流时则不启动 Docker Job。

供应商原生 Local API 的安全校验并未因上述修复改变。官方文档描述的是客户端中“**启用安全校验后**”每次请求必须验证 Key；官方 CLI 的公开启动参数只明确支持 `ads start -k <KEY>` 作为**启动凭证**，没有查到可确认单独启用逐请求安全校验的正式 CLI 参数。故应将“错误/空 Key 也被接受”记录为已验证的运行时安全事实，而不是把命令行成功登录等同于 HTTP API 安全，也不能直接断言供应商存在何种内部实现 bug。有关启用方法须由 AdsPower 官方确认。


## 通用浏览器会话契约（自有页面测试）

新增 `owned_browser_session.py`，定义两个明确区分生命周期的短时会话：

- `local_browser_session(options)`：新建原生 `DrissionPage.Chromium` 和空白标签页，退出时关闭标签并调用 `browser.quit(del_data=True)` 清理该临时目录。
- `managed_browser_session(profile_id, config)`：通过已有的、已验证的 `temporary_managed_browser` 获取 AdsPower Chromium，然后**新建标签页**；退出时关闭标签，再由官方 CLI 核验和关闭该已选择的浏览器环境，**绝不调用** `browser.quit(del_data=True)` 删除已保存的环境。

两者均提供只读的 `session.browser`、`session.page`、`session.backend` 属性，便于在自有页面测试中验证通用 DrissionPage 页面接口与清理行为。当前自有页面 CDP 冒烟测试已经使用 AdsPower 会话契约。新增测试覆盖正常退出、调用者异常以及创建标签失败。

**范围说明**：此通用生命周期适配层用于自有页面测试；第三方注册使用独立的 `adspower_registration.py` 租约池和 `registration_managed_browser` 所有权路径。两者共享 CLI 关闭与持久 claim 校验，但权限开关、调用入口和验收场景分开。供应商 HTTP API 未强制鉴权的问题保持独立追踪。


## 自有注册沙箱端到端验收（2026-12-09 新增）

新增 `owned_signup_sandbox.py` 和 `owned_signup_e2e.py`，利用 #152 的 `BrowserSession` 契约，在**本机临时 HTTP 服务器**上测试页面加载、模拟邮箱输入、提交、模拟验证码确认和完成页；两种浏览器后端走相同的测试逻辑。服务器只监听 `127.0.0.1` 的随机端口，使用每次运行随机生成的访问令牌，只接受 `@example.test` 模拟邮箱；数据只在内存中存在。**不会生成第三方账号、发送邮件或连接第三方注册网站。**

- 原生 Chromium 手动验收：`python -m scripts.owned_signup_e2e --backend chromium --confirm`。
- 已有 AdsPower 环境手动验收：先保存 `adspower_enabled=true`、`adspower_managed_cli_owned_page=true` 和允许的 `adspower_profile_ids`，在同一可信 Linux 用户下启动项目托管 CLI，执行 `python -m scripts.owned_signup_e2e --backend adspower --profile-id 已保存ID --confirm`。
- WebUI 中刷新已选环境列表后，可点击「验证自有注册沙箱（模拟账号）」。入口复用本机同源 POST 限制，须明确确认，只会启动一个已保存且未被打开的环境。
- 无凭证 CI 运行 `python -m pytest -q tests/test_owned_signup_sandbox.py tests/test_owned_browser_session.py tests/test_adspower_web.py`，验证本地真实 HTTP 请求、错误输入、无令牌访问拒绝、两个后端的一致页面逻辑、异常时清理和 UI 权限。CI 不会自动启动真实 AdsPower 环境。
- 已有 AdsPower 环境必须保留；测试结束时通过现有受验证的官方 CLI 生命周期关闭，本代码绝不使用原生临时配置目录删除方式处理该环境。
- AdsPower SunBrowser 157 不会确认 DrissionPage 4.1.1.4 发出的原生 `Input.dispatchMouseEvent`，因此该自有夹具在 AdsPower 后端使用 DOM 提交，并等待本地服务器实际收到 `/signup` 与 `/verify` POST；原生 Chromium 仍使用物理点击。该差异只属于自有夹具的输入适配，不改变第三方注册或批量环境调度。

这是一项独立的自有沙箱工程能力；第三方注册调度由前述 `adspower_managed_cli_registration` 路径提供。两者都**不生成或修改指纹，也不修改供应商 HTTP 逐请求鉴权行为**。先前验证通过的自有 `data:` 页面/CDP 实机检查也不等价于第三方注册实机验收。生产环境必须继续保持 Loopback/CDP 端口不可公开访问。

## 自动自有沙箱实机验收

`AdsPower owned sandbox acceptance (automatic)` 在自有浏览器沙箱、相关 CLI 运行时、Docker 镜像或依赖文件的变更合入 `main` 后自动触发。它复用现有 `adspower-acceptance` Environment 中的 `ADS_API_KEY` 与单个专用测试环境 `ADS_ACCEPTANCE_PROFILE_ID`；默认 Chrome 内核版本为 157，可通过 Environment 变量 `ADS_ACCEPTANCE_KERNEL_VERSION` 覆盖。已有 Environment 审批规则仍然生效。自动与手动实机验收共享并发组，测试只针对自有回环沙箱与单个指定环境的生命周期，不运行第三方注册任务。原手动工作流及独立供应商 HTTP 鉴权检查保持不变。没有凭证、内核不匹配或测试失败均不会标记通过。

<details>
<summary>历史验收记录 · 2026 年 12 月</summary>

## 真实环境测试报告核验（2026-12-08）

报告在 Linux 虚拟机上复现了 npm 证书链失败：企业或受限网络需要受信任的 `NODE_EXTRA_CA_CERTS`，有时还需要 `NODE_USE_ENV_PROXY=1`。安装器和本机 CLI 现只透传白名单中的证书、代理配置，不透传 `NODE_OPTIONS`、账户其他凭证或 npm 令牌。安装预览需人工点击，异常仅返回脱敏的固定类别（证书、网络、超时、执行失败）；不会把供应商控制台输出原样发给网页。

对于启动时出现的 `ERROR - ERR` 和 `ERROR - INVALID`，仅能判断供应商拒绝了本次启动；**不能从该信号断定 API Key 失效**。供应商错误提示允许“登录状态无效”或“API Key 错误”两种解释。AdsPower 官网明确说明独立 CLI 不共享 Mac 桌面端的本地缓存/内核；Mac 桌面端显示 Local API 成功并不能证明 Linux 独立运行时已通过认证。官方也允许一个 API Key 在多个设备以无界面方式使用，所以不要单凭不同设备就建议重置 Key。建议先在拥有合法权限的测试机核实 API Key、账号会话/权限、出网 IP、系统时钟和 Node 信任链，再由官方支持确认服务端拒绝的具体原因。

**密钥落盘注意**：AdsPower 官方 CLI 自身可能把 API Key 以明文保存在供应商管理的 `.adspowerCli` store / PID 记录中。项目把这份状态限制在独立的 0700 HOME 下，但不能保证供应商完全不落盘；只能在受信任的隔离用户或容器中使用。**不要手动修改 CLI 的 store JSON 中的 `apiKey` 或 `pid`**：这是供应商内部状态，删除字段可能损坏正常启动/停止。结束使用后先通过官方命令停止，再在确认运行时不再使用的情况下清理整个专用目录。

官方 Local API 文档要求最多 **1 次/秒**，因此项目保留了全局 1 秒限流；UI 可能需要数秒完成多个查询。这是兼容性保护，不是需要绕过的性能缺陷。检查 `/status` 仅表示运行时可达，返回的 `authenticated: null` 和 `profile_permission: not_checked` 不表示登录失败；环境目录请求成功才能进一步证明目录权限。数量上限是用户配置元数据，不等于实际会员权益。

官方 npm 依赖过时/漏洞提示应交由供应商修复，项目不会未经验证替换其依赖；使用固定实际发布版本并在可信部署环境审计供应链。可选 Sidecar 的 `latest` 标签可能漂移，正式部署前应固定经过实际验证的镜像摘要。

## 失败启动后的残留进程处理（2026-12-08）

供应商 CLI 在云端认证被拒绝时可能留下独立的 Node 子进程，即使本地 API 未启动。项目在启动失败后会尝试通过官方 `ads stop` 回收**明确属于本项目安装目录且 PID 与隔离 HOME 中供应商状态文件一致**的子进程；手动停止入口也支持清理此类残留。为了避免 PID 复用导致误杀其他进程，只有在 Linux `/proc` 命令行可核对进程实际路径时才执行自动清理。如果状态文件损坏、版本内部格式变更或进程无法归属，将不发送终止信号，需要人工检查。出现 `runtime_cleanup_failed` 或 `runtime_cleanup_unverified` 时不要反复启动，先核实专用运行时的进程状态。WebUI 无法连接时返回 `authenticated: null`，并不代表 Key 无效。

## 第三轮实机复测与认证边界（2026-12-08）

PR #136 的实机报告验证了失败启动清理、不可达时的认证未知状态和 favicon 路由，报告记录全量测试 590 通过、10 跳过、0 失败。独立运行时启动仍被供应商拒绝；不能把清理成功视为认证成功。

- 桌面 Local API 在安全校验关闭时返回 `code: 0`，只能验证已登录会话及接口可用，不能验证所提交的 Key。请参考[官方 API 概述](https://localapi-doc-zh.adspower.net/docs/Udx0pH)核对安全校验。密钥若被粘贴到对话、报告或共享文件中，应视为可能暴露，并通过官方账号管理重置，不要复用旧值。
- 官方 [CLI 说明](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD)公开支持 `ADS_API_KEY`，并未规定必须先执行 `ads login`。本次报告观察到 npm 2.1.7 内有凭证存储提示提及 `ads login`，但命令帮助中没有该入口；官方 GitHub main 的 package.json 仍为 2.1.6。不能据此认定独立 CLI 必须有桌面会话或 D-Bus/keyring。发布包差异及该提示所属功能须由供应商确认，不要自行替换供应商认证代码或复制会话文件。
- 报告中的 Linux 测试机无法直连供应商，且采用 TLS 拦截代理。HTTP 200 仅证明收到 HTTP 响应，不证明认证链路与官方预期一致。非公开接口的手工请求和正式 CLI 请求不等价，不能用相同错误码证明密钥有效或无效。超级管理员角色也不能单独证明所有产品和运行时的授权资格。
- 真实验收仍未通过。请向 AdsPower 支持提供脱敏的 CLI 版本、操作系统/Node 版本、时间、错误类别及网络环境，核实该账号的独立运行时授权、2.1.7 发布来源和凭证存储依赖。不发送密钥、不关闭 TLS 验证、不修改供应商内部认证状态。项目没有实现替代登录或绕过认证的入口。

## macOS 独立运行时报告与安全校验（2026-12-08）

最新报告在 macOS arm64 / CLI 2.1.7 上观察到独立运行时启动成功，但正确、错误和缺失 Authorization 的只读环境查询均返回 code 0。真实桌面 App 在安全校验开启时接受正确 Key，并拒绝不匹配的 Key。这是两条不同认证链路；不能把独立 CLI 的可达性、退出码或只读响应等同于云端认证。报告中内部接口的直接请求不等同于运行时实际请求，区域差异仍是未证实假设。此前版本对照还澄清了 `login` 提示属于另一客户端授权模式，不是普通独立 CLI 的必要前提。

项目现在在返回环境目录或执行人工选择的自有页面测试前，通过相同的只读回环接口检查缺失凭证和错误凭证均被明确拒绝，并检查正确凭证的有效响应。若接口接受任一无效凭证，或者拒绝原因无法确认，项目拒绝继续操作；负向响应不返回给网页、不记录原始数据。检查遵循已有每秒一次限流。此措施仅验证本地接口的认证行为，不证明云端认证或会员授权，也不能替代官方服务自身的访问控制。不要将管理接口暴露到互联网；若校验不生效，应通过官方支持的设置处理，不使用未公开启动参数、内部接口或客户端凭证绕过校验。

报告中的浏览器内核来自既有 App 安装，独立内核安装仍未完成；不能将此标为完整 Linux 验收。本次不扩展平台支持、自动环境管理、第三方注册或供应商内部认证逻辑。

## GitHub Actions 实机结果与独立 CLI 安全校验限制（2026-12-09）

[Run #48105775301](https://github.com/AaronL725/grok-register/actions/runs/48105775301) 在 GitHub-hosted Ubuntu 24.04 / Node.js 22 上成功安装并启动官方 `adspower-browser@2.1.7`。但只读环境目录接口在不发送 Authorization 请求头时仍返回成功，因此检查在第一项负向对照处以 `authentication_not_enforced` 拒绝继续；未执行随机错误 Key 和正确 Key 的后续对照，也未验证浏览器内核或完整浏览器连接。不能据此声称云端认证通过、Key 无效或整个 AdsPower 扩展已经验收成功。

AdsPower 的[官方 Local API 概述](https://localapi-doc-zh.adspower.net/docs/Udx0pH)确认安全校验是独立开关，位于「自动化 → API → 安全校验」。其[2025-09-26 更新日志](https://help.adspower.net/docs/chan-pin-geng-xin-ri-zhi-2025-09-26)说明旧账号曾默认关闭、新账号默认开启。与此同时，[官方独立 CLI 源码](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/src/index.ts)和公开命令文档没有列出开启独立 Runtime 安全校验的正式选项；独立 CLI 不共享桌面 App 的本地运行目录。**不能假设切换桌面端设置即可修复独立 CLI，也不能为通过检查而关闭项目的安全验证。** 已在 [Issue #138](https://github.com/AaronL725/grok-register/issues/138) 汇总证据和提交供应商所需回答的问题。取得官方支持的独立 Runtime 安全配置后，才重新执行手动只读验收。

## 实际浏览器与 CDP 自有页面验收（2026-12-09）

最新手动 [Actions #48111018418](https://github.com/AaronL725/grok-register/actions/runs/48111018418) 证明官方 CLI 2.1.7 在 Ubuntu 上能够启动并执行 `ads get-browser-list`。但随后的 HTTP 请求对随机错误 Key 仍然接受，严格的逐请求安全检查因此失败；此前工作流根本没有尝试启动浏览器内核或连接 CDP，不能把它作为真实浏览器验收。

本项目现在提供**明确启用、单环境、只访问自建页面**的浏览器验收：

1. 在独占、受信任的 Linux 主机 WebUI 中开启 `adspower_enabled`、`adspower_managed_cli_readonly`、`adspower_managed_cli_owned_page`；在 `adspower_profile_ids` 中保存要手动操作的已有环境 ID。后两项分别负责既有环境目录查询和自有页面浏览器测试，默认均关闭。
2. 如果缺少 Chrome 内核，在 `adspower_kernel_version` 填写与该环境匹配的**具体 Chrome 主版本号**（例如 157），保存设置后，启动项目自己的 CLI，再点击「确认安装 Chrome 内核」。这仅使用官方 `ads download-kernel`，限时执行，并要求最终返回 `completed`，仅下载进度 100% 不算安装完成。不创建新环境、不修改环境指纹。
3. 点击「检查运行时与既有环境」，在已选择的环境上点击「测试自有页面」。项目检查专用 Linux 运行时与本机 PID、账号启动凭证一致，确认环境尚未打开，再调用官方 `ads open-browser` 启动**一个**环境，获取仅限回环地址的 CDP WebSocket，用 DrissionPage 打开 `data:` 自建页面并核对内容，最后调用官方 `ads close-browser`。启动和关闭是现实浏览器操作，可能影响所选环境的本机会话状态；请使用专门的测试环境。
4. 也可在同一项目用户下执行 `python -m scripts.adspower_study kernel-install 157 --confirm` 和 `python -m scripts.adspower_study smoke <已保存的环境ID> --confirm`。只有已启用相应设置并具有本机可信运行时时才执行。

手动 GitHub Actions 也新增 `run_owned_browser_smoke`（默认 false）、`download_kernel` 和 `kernel_version` 输入。要让 Actions 实际操作**一个已有的个人测试环境**，先通过 GitHub Settings → Environments → `adspower-acceptance` → Environment secrets，私下设置 `ADS_ACCEPTANCE_PROFILE_ID`（与 `ADS_API_KEY` 同级）；然后在默认分支 Actions 中勾选 `authorized` 和 `run_owned_browser_smoke`，必要时勾选内核安装并填写版本。工作流通过官方 CLI 启动该环境、用 Playwright 连接本机 CDP 验证 `data:` 页面，并主动关闭；不上传环境列表、CDP 地址、Key 或网页内容。内核安装及首次启动在临时 GitHub Runner 上可能较慢，且每次新运行的内核缓存不一定保留。

**验收区分**：`Owned browser/CDP smoke: PASS` 才能证明此次 Linux Runner 的指定环境实际启动并连接页面。HTTP Local API 逐请求鉴权仍由原有独立安全检查判断；其失败可能使整项工作流显示红色，不能抹掉已打印的浏览器验收结果，也不能据此宣称供应商 API 已修复。此功能仅适用于自有测试页，不会将 AdsPower 接入第三方平台注册、规避网站风控或环境轮换。新的代码通过 CI 只能证明代码行为，**不代表真实内核和 CDP 已经被实际验证**。

</details>
