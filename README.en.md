<div align="center">

[![Grok Register — GUI, CLI and WebUI registration automation toolkit](assets/banner.png)](https://github.com/AaronL725/grok-register)

<p><a href="README.md">简体中文</a> | <strong>English</strong></p>

Grok Register is a Python-and-Chromium registration automation tool with GUI, CLI, and WebUI interfaces, five email sources, optional concurrency and proxy pools, SSO risk screening, account persistence, pending recovery, grok2api integration, and CPA/OIDC export.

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
> This project is intended only for automation workflow research, test-environment validation, and personal learning. Users are responsible for complying with the target website's terms of service, applicable local laws and regulations, and third-party service restrictions. Do not use this project for abuse, bypassing platform restrictions, or unauthorized commercial purposes.

## Table of contents

- [Features](#features)
- [Quick start](#quick-start)
- [Workspace tour](#workspace-tour)
- [Configuration](#configuration)
- [Dependency health checks](#dependency-health-checks)
- [Data and recovery](#data-and-recovery)
- [Docker operations](#docker-operations)
- [WebUI access control](#webui-access-control)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Working with AI agents](#working-with-ai-agents)
- [Guides](#guides)
- [License](#license)
- [Acknowledgments](#acknowledgments)
- [Star History](#star-history)

## ❤️ Sponsors

<sub>│&nbsp; For advertising partnerships, contact me: <a href="https://qm.qq.com/q/jnxElRk2Zy"><strong><code>2309501984</code></strong></a></sub>

<details open>
<summary>Click to collapse</summary>

<table width="100%">
  <tr>
    <td width="100%">
      <a href="https://www.ipwo.net/?ref=githubgrokregister">
        <img alt="IPWO Residential Proxies" src="./assets/ipwo-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>Need reliable residential IPs? Try <a href="https://www.ipwo.net/?ref=githubgrokregister">IPWO</a> residential proxies.<br>
        Coverage in <strong><code>195+</code></strong> countries and regions<br>
        Genuine residential IPs<br>
        Supports HTTP / HTTPS / SOCKS5<br>
        Static IPs from <strong><code>CNY 9.9 per IP per month</code></strong><br>
        Ideal for automated registration, account management, data collection and cross-border business. Works with browser automation tools and proxy pools. Try it for free and use code <strong><code>0205</code></strong> to save <strong><code>10%</code></strong></sub></p>
    </td>
  </tr>
  <tr>
    <td width="100%">
      <a href="https://www.adspower.net/share/ZD0o6F">
        <img alt="AdsPower Antidetect Browser" src="./assets/adspower-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>AdsPower Antidetect Browser is a secure multi-account management tool trusted by over 10 million users worldwide.<br>
        Create an independent browser environment for each account and securely manage thousands of accounts on one computer, helping reduce account suspension risks. Suitable for all multi-account and IP isolation scenarios.<br>
        Register for AdsPower using this link to claim a free one-week membership with 10 browser profiles (manually activate it via “Free Trial” in the lower-left corner of the client):&nbsp;<a href="https://www.adspower.net/share/ZD0o6F"><strong><code>ZD0o6F</code></strong></a>
      </sub></p>
    </td>
  </tr>
  <tr>
    <td width="100%">
      <a href="https://vmcardio.com/zh/register?code=OPLFY8E5WC">
        <img alt="VMcard · Virtual cards for AI subscription services" src="./assets/vmcard-banner-rounded.svg" width="100%" />
      </a>
      <p><sub>VMcard · Virtual cards for AI subscription services<br>
        VMcard helps AI subscription agencies and API relay operators manage individual and bulk subscriptions for ChatGPT Plus/Pro, Claude, Gemini, Cursor and other AI services. Choose from Visa and Mastercard BINs across multiple regions, top up with USDT, issue cards in bulk and automate management via API. Card issuance costs <strong><code>$1/card</code></strong> and the top-up fee is <strong><code>1%</code></strong>. Contact the <a href="https://t.me/Vmcardio_yuki">business manager</a> with your transaction history to request a custom rate.
      </sub></p>
    </td>
  </tr>
</table>

</details>

## Features

- **Before a task** · Inspect configuration and check local dependencies offline. Connectivity checks are opt-in.
- **While running** · Follow progress and logs in the WebUI. Browser interactions still use Chromium when you choose the CLI.
- **After a task** · Review account records, attempt history and failure screenshots. SQLite stores the primary record, with separate status for legacy exports and optional integrations.

### Choose an interface

| Interface | Best for | Requirements |
| --- | --- | --- |
| GUI | Desktop settings and logs | Python + Tkinter |
| CLI | Dependency checks and file recovery | Python |
| WebUI | Reviewing tasks, accounts and history | Docker or a local frontend build |

```mermaid
flowchart TD
    A["First visit"] --> B["Use the packaged console"]
    A --> C["Use local Python"]
    B --> D["Docker Compose"]
    C --> E["Offline check"]
    E --> F["Desktop or CLI"]
    E --> G["Build the WebUI"]
```

## Quick start

Both paths start in the repository root. If you have a checkout, open that directory and skip the clone.

```bash
git clone https://github.com/AaronL725/grok-register.git
cd grok-register
```

### Docker console

From the repository root on an AMD64 host with Docker Compose v2, run:

```bash
docker compose up -d --build
docker compose ps
```

When `app` is healthy, open the [local console](http://127.0.0.1:8092). The first start initializes the configuration volume. Use `docker compose down` to stop and keep your data. Adding `-v` deletes the named volumes. See [Deployment and backups](docs/docker.en.md).

### Local Python environment

Install Python 3.9+ and Chrome or Chromium. The desktop app also needs Tkinter. Create a virtual environment in the repository root:

```bash
python -m venv .venv
```

Run `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. Install the dependencies and run an offline check:

```bash
python -m pip install -r requirements.txt
python grok_register_ttk.py check
```

`Ready` means the required static checks passed. External services may still be unavailable. For `Needs attention`, inspect required items marked `ERROR` and see [Health checks](docs/health-check.en.md). This check never starts registration.

| Goal | Next step |
| --- | --- |
| Open the desktop app | `python grok_register_ttk.py` |
| Review task settings in a terminal | `python grok_register_ttk.py cli` validates settings and waits for `start` before running |
| Use the WebUI locally | Follow the [frontend build guide](frontend/README.md) to install web dependencies and build the app |
| Upgrade an existing installation | Stop writers, back up configuration and data, then review [SQLite and legacy files](docs/storage.md) |

### Run the WebUI from source

Skip this section if you use Docker. For a local build, install Node.js 22.12+ and activate your Python environment first.

```bash
python -m pip install -r requirements-web.txt
cd frontend
npm install
npm run build
cd ..
python -m web.server
```

### Verify the installation

| Check | How | Expected result |
| --- | --- | --- |
| Python | `python --version` | 3.9+ |
| Tkinter | `python -m tkinter` | A demo window opens on a graphical desktop |
| Docker | `docker compose ps` | Service becomes healthy after startup |
| FastAPI | [GET /health](http://127.0.0.1:8092/health) | `{"ok":true}` |
| WebUI | [127.0.0.1:8092](http://127.0.0.1:8092) | Workspace or login screen |

## Workspace tour

On your first visit, open **Checks** on Overview. After changing settings elsewhere, return to Overview to confirm the status.

| Page | What to look for |
| --- | --- |
| Overview | Current status, progress, checks and recent activity |
| Configuration | Current settings and save status |
| Proxy pool | Sources, parsing statistics and node status |
| Mailbox pool | Outlook files, drafts and version conflicts |
| Activity log | Events and errors in the current session |
| Accounts | Saved records, authorization and export outcomes |
| Task history | Past runs, failed stages, screenshots and reauthentication outcomes |

### Example: why is there a warning if the success count stayed the same?

1. Open **Task history** and note the run time and failed stage.
2. Check **Accounts** for the saved record.
3. If SQLite contains it, review the TXT, CPA and Grok2API outcomes separately.
4. If only the export failed, check free space and directory permissions. Avoid resubmitting a successful task.

## Configuration

The app reads `config.json` in the repository root by default. Set `GROK_REGISTER_CONFIG_FILE` to use another path. If the file is absent, the app loads defaults. You can open the UI before completing configuration. The [full template](config.example.json) contains placeholders. Keep your existing settings when upgrading. Docker has its own [template](config.docker.example.json) and volumes.

> [!IMPORTANT]
> CPA/OIDC export is enabled by default. Set `cpa_export_enabled` to `false` before running if you do not need it. Configuration, databases, exports and screenshots can contain credentials. Keep them private. Start tasks from only one interface at a time.

### Where settings come from

```mermaid
flowchart TD
    A["Application starts"] --> B["Resolve configuration path"]
    B --> C["File present, read JSON"]
    B --> D["File absent, use defaults"]
    C --> E["Check structure and types"]
    D --> E
    E --> F["Load settings"]
    F --> G["Check requirements before a task"]
```

A missing file and a malformed file have different outcomes. If JSON parsing fails, preserve the original and fix its syntax before restarting.

### Minimal configuration example

This example turns off optional export. If you already have a configuration file, edit only the relevant field.

```json
{
  "cpa_export_enabled": false
}
```

This example contains no service credentials. Offline checks may still report missing dependencies.

### Check local file syntax

Run this in the directory containing `config.json`. It checks JSON syntax without printing your settings.

```bash
python -c "import json, pathlib; json.loads(pathlib.Path('config.json').read_text(encoding='utf-8')); print('JSON OK')"
```

### Basic configuration

| Setting | Description |
| --- | --- |
| `database_path` | SQLite file, default `./data/grok-register.sqlite3` |
| `email_provider` | `duckmail` / `yyds` / `cloudflare` / `cloudmail` / `outlook` |
| `register_count` | Number of registrations in the current batch |
| `enable_nsfw` | Whether to attempt to enable NSFW after registration |
| `sso_risk_gate_enabled` | Whether to check grok.com `botFlagSource` / `policy=deny` before storage; default `true` |
| `sso_risk_rejected_file` | File for quarantined SSO records; default `./sso_risk_rejected.txt` |
| `proxy_mode` | `auto` / `direct` / `single` / `pool` |

## Dependency health checks

| Entry point | Question |
| --- | --- |
| `GET /health` | Is the web service responding? |
| `check` | Are local dependencies and settings ready? |
| `check --connectivity` | Can the browser and configured endpoints pass their connection checks? |

Reachability does not guarantee a successful task. For HTTP 409, wait for the active task or maintenance operation to finish.

The command exits with code `0` when all required checks pass and `1` when a required check fails.

### GUI and WebUI

- GUI: click **静态依赖检查** or **联网依赖检查**.
- WebUI: open **Checks** on Overview, then choose **Static check** or **Connectivity check**.

### Status semantics

Each check is `OK`, `WARN`, or `ERROR`, and identifies whether the dependency is required or optional.

- A required `ERROR` changes the overall result to `Needs attention`.
- An optional `WARN` does not block `Ready`. CPA and Grok2API are optional post-processing integrations.
The report does not include mailbox passwords, refresh tokens, API keys, proxy credentials, or access tokens.

## Data and recovery

Check the database before examining derived files. The diagram covers ordinary results. Quarantined records follow a separate path.

```mermaid
flowchart TD
    A["Ordinary result"] --> B{"SQLite committed?"}
    B -->|Yes| C["Record saved"]
    C --> D["Check TXT export"]
    B -->|No| E{"Pending entry written?"}
    E -->|Yes| F["Back up queue, recover TXT"]
    E -->|No| G["Preserve logs, inspect storage"]
```

### Identify the failed operation

| Symptom | Action |
| --- | --- |
| SQLite committed but legacy TXT export failed | The account is saved. Check the database record and export directory permissions before doing anything else |
| Primary save failed and a normal pending entry exists | Back up the queue. The command below restores TXT records. A subsequent legacy scan handles database import |
| Both writes failed | Downstream publishing stops. Check disk space, permissions and logs. An entry that was never queued cannot be recovered from that queue |
| Quarantine write failed | Keep risk pending separate from the normal queue |
| CPA or Grok2API warning | Check that integration separately. The committed account remains saved |

> A positive risk match sends the result to quarantine and skips downstream integrations. A failed request or missing risk fields can leave the check inconclusive while saving continues. A saved record alone does not establish that screening succeeded.

### File locations

[SQLite](docs/storage.md) is the primary record. The default database is `./data/grok-register.sqlite3`. Registration diagnostics live in `diagnostics/registration/` beside that file. See [Docker](docs/docker.en.md) for volume paths.

### Before recovering data

- Normal queue: back up `accounts_*.txt.pending.jsonl` and follow the [recovery guide](docs/results.en.md).
- Quarantine queue: never use the ordinary `retry-pending` command on `<sso_risk_rejected_file>.pending.jsonl`.
- Output directories, configuration volumes, databases and screenshots may contain credentials. Share only redacted excerpts in issues.

## Docker operations

### Persistent data

Compose creates two named volumes:

| Volume | Contents |
| --- | --- |
| `grok-register-config` | `config.json` |
| `grok-register-data` | SQLite database, account TXT/pending files, mailbox credentials, Outlook mailbox pool, risk quarantine, proxy state, tokens, CPA credentials, and browser screenshots |

Recreating the container or running `docker compose down` does not remove these volumes.

**Do not run `docker compose down -v` unless you intend to delete all persistent data.**

### Status and backups

```bash
docker compose ps
docker compose logs --tail=50 app
docker compose exec app test -r /app/config/config.json
```

The last command checks readability and normally prints nothing on success. Stop all writers before backing up. Keep the database and WAL from the same snapshot. See [Docker backup and restore](docs/docker.en.md).

## WebUI access control

The WebUI remains local-only by default and does not require a login. Enable single-admin authentication when the WebUI is placed behind a reverse proxy for controlled remote access.

### Settings

| Variable | Description |
| --- | --- |
| `GROK_REGISTER_AUTH_USERNAME` | Admin username; defaults to `admin` |
| `GROK_REGISTER_AUTH_PASSWORD` | Login password; setting it enables authentication |
| `GROK_REGISTER_SESSION_SECRET` | Session-signing secret; required when authentication is enabled and must be at least 16 bytes |
| `GROK_REGISTER_SESSION_TTL_SECONDS` | Session lifetime in seconds; defaults to `43200` and is clamped to 5 minutes through 7 days |
| `GROK_REGISTER_ALLOWED_HOSTS` | Comma-separated allowed Host values for the reverse proxy; use hostnames or IPs without a scheme |

A reverse proxy must preserve the Host header and forward the HTTPS scheme correctly. Read [WebUI authentication](docs/webui-auth.en.md) before enabling remote access. Keep the console off the public internet.

### Verify the deployment

1. Open the home page in a fresh browser session. With authentication enabled, expect the login page. A successful `/health` response cannot verify authentication.
2. Sign in and check that settings load. For HTTP 403, compare the browser URL with the forwarded host and scheme.
3. Sign out and refresh. Restarting the server also invalidates existing sessions.

Compose reads the variables above. After changing them, run `docker compose up -d` from the repository root. See [Docker deployment](docs/docker.en.md). Keep passwords, session secrets and internal hostnames out of version control.

## Troubleshooting

### The console does not open

1. Confirm the process is running. In Docker, inspect `docker compose ps` and `docker compose logs --tail=50 app`.
2. Open the [local health endpoint](http://127.0.0.1:8092/health). A response of `{"ok":true}` only confirms the API is responding.
3. If the home page returns 503 with build instructions, [rebuild the frontend](frontend/README.md). For an authentication configuration error, check [login settings](docs/webui-auth.en.md).
4. Once the UI opens, run a [static check](docs/health-check.en.md). Include your OS, version, interface and redacted error when reporting issues. Keep databases, configuration, cookies and full logs private.

### HTTP 409 after switching databases

Reload the account list and confirm the database and selection before proceeding. Never replay an old deletion request automatically. For an editor conflict, save your draft separately and reload the current mailbox file. See [Storage](docs/storage.md).

### When the home page and health endpoint disagree

```mermaid
flowchart TD
    A["Home page unavailable"] --> B{"Health endpoint responds?"}
    B -->|No| C["Check process and port"]
    B -->|Yes| D["Read the home page error"]
    D --> E["Missing build, inspect dist"]
    D --> F["Auth error, inspect settings"]
```

During development, Vite serves port 5173 and FastAPI serves port 8092. After a React source edit, port 8092 still serves the last build.

## Project structure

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

### Where to start reading

| Change | Entry points and invariants |
| --- | --- |
| Configuration | [app_config.py](app_config.py) separates structural checks from run requirements. Keep templates and UI fields in sync |
| Interfaces | [GUI and CLI](grok_register_ttk.py) and the [web API](web/server.py) share the task engine. [App.tsx](frontend/src/app/App.tsx) coordinates UI state |
| Browser and tasks | [Flow](registration_flow.py) determines stages and outcomes. [Parallel coordination](registration_parallel.py) manages workers. Preserve diagnostics for uncertain submissions |
| Data | [Persistence](storage/account_service.py) commits SQLite before TXT export. [Legacy import](storage/legacy_import.py) handles older files. See [database.py](storage/database.py) for migrations |
| Access | [Sessions](web/auth.py) work together with [request checks](web/server.py). Update [frontend types](frontend/src/lib/api.ts) when changing endpoints |

### Before submitting a change

From the repository root in an active Python virtual environment, run:

```bash
python -m pip install -r requirements-web.txt pytest
python -m pytest -q tests/test_documentation_contracts.py
python -m pytest -q
```

[CI](.github/workflows/tests.yml) covers Python 3.9 and 3.13, frontend builds, cross-browser checks and Docker. Headless Linux GUI layout tests use Xvfb. See [frontend development](frontend/README.md) for npm commands. Use isolated test data and check diffs for credentials, personal data and screenshots.

## Working with AI agents

Give the agent a task, relevant files and acceptance criteria. Check the current branch and working tree before selecting a starting point below.

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
```

### Match a task to source and tests

| Task | Read first | Check |
| --- | --- | --- |
| Docs and examples | [config.example.json](config.example.json) | [test_documentation_contracts.py](tests/test_documentation_contracts.py) |
| Configuration defaults | [DEFAULT_CONFIG](app_config.py) | [test_storage_config.py](tests/test_storage_config.py) |
| Health checks | [run_health_checks](preflight.py) | [test_preflight.py](tests/test_preflight.py) |
| Overview layout | [OverviewPage](frontend/src/app/WorkspaceViews.tsx) · [CSS](frontend/src/styles.css) | [contracts.test.mjs](frontend/tests/contracts.test.mjs) |
| Login and sessions | [auth.py](web/auth.py) · [server.py](web/server.py) | [test_web_auth.py](tests/test_web_auth.py) |
| Database migrations | [Database](storage/database.py) | [test_database.py](tests/test_database.py) |
| Legacy import | [legacy_import.py](storage/legacy_import.py) | [test_legacy_import.py](tests/test_legacy_import.py) |
| Pending recovery | [retry_pending_file](account_outputs.py) | [test_pending_recovery.py](tests/test_pending_recovery.py) |

### Run focused checks

Start in the repository root with development dependencies installed. Choose the commands that match your change.

```bash
# Docs and configuration examples
python -m unittest tests.test_documentation_contracts

# Persistence and recovery
python -m unittest tests.test_database tests.test_account_service tests.test_pending_recovery
```

For frontend changes, install npm dependencies and check component contracts, types and the build in `frontend`.

```bash
cd frontend
npm install
npm test
npm run build
cd ..
```

### Copyable task brief

```text
Goal: fix [reproducible symptom]. Expected behavior: [observable outcome].
Scope: start with [entry file or symbol] and [related test]. Trace the actual calls.
Reproduce with temporary files and synthetic data. Confirm the symptom first.
Make a focused change. Preserve unrelated edits and avoid private settings or accounts.
Verify with [test command] and [edge case]. Check desktop and mobile for UI changes.
Report changed files, rationale, test results and anything still unverified.
```

### Example task: correct a documented default

1. Find the field in `app_config.py` and compare the full and Docker templates.
2. Distinguish the application default, container override and user setting.
3. Correct the affected text in both READMEs and the relevant guides.
4. Run the documentation tests, check relative links and examples, and report the commands used.

## Guides

| Topic | Documentation |
| --- | --- |
| Configuration | [Fields, email and integrations](docs/configuration.en.md) · [Proxy pool](docs/proxy-pool.en.md) · [Experimental AdsPower integration](docs/adspower-cli.en.md) |
| Deployment and access | [Docker](docs/docker.en.md) · [WebUI login and reverse proxy](docs/webui-auth.en.md) |
| Data and recovery | [Results and pending files](docs/results.en.md) · [SQLite](docs/storage.md) · [Reauthentication](docs/reauthentication.en.md) |
| Support | [Health checks](docs/health-check.en.md) · [Troubleshooting](docs/troubleshooting.en.md) · [File a redacted issue](https://github.com/AaronL725/grok-register/issues) |
| Contributing | [Modules and tests](docs/development.en.md) · [Frontend development](frontend/README.md) |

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
