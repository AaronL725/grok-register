<div align="center">

[![Grok Register — GUI, CLI and WebUI registration automation toolkit](assets/banner.png)](https://github.com/AaronL725/grok-register)

<p><a href="README.md">简体中文</a> | <strong>English</strong></p>

Grok Register is a Python and Chromium toolkit for authorized registration tests. The desktop app, CLI and local web console share a configuration file and a SQLite database.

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

**[Quick start](#quick-start) · [Configuration](docs/configuration.en.md) · [Troubleshooting](docs/troubleshooting.en.md) · [Development](docs/development.en.md)**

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

## Quick start

Choose Docker for a packaged web console. Choose Python for the desktop app, offline checks or development. You only need one setup.

### Docker console

From the repository root on an AMD64 host with Docker Compose v2, run:

```bash
docker compose up -d --build
docker compose ps
```

When `app` is healthy, open the [local console](http://127.0.0.1:8092). The first start initializes the configuration volume. Use `docker compose down` to stop and keep your data. Adding `-v` deletes the named volumes. See [Deployment and backups](docs/docker.en.md).

### Local Python environment

Install Python 3.9+ and Chrome or Chromium. The desktop app also needs Tkinter. Clone the repository and create a virtual environment:

```bash
git clone https://github.com/AaronL725/grok-register.git
cd grok-register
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

### First configuration

The app reads `config.json` in the repository root by default. Set `GROK_REGISTER_CONFIG_FILE` to use another path. If the file is absent, the app loads defaults. You can open the UI before completing configuration. The [full template](config.example.json) contains placeholders. Keep your existing settings when upgrading. Docker has its own [template](config.docker.example.json) and volumes.

> [!IMPORTANT]
> CPA/OIDC export is enabled by default. Set `cpa_export_enabled` to `false` before running if you do not need it. Configuration, databases, exports and screenshots can contain credentials. Keep them private. Start tasks from only one interface at a time.

## Guides

| Topic | Documentation |
| --- | --- |
| Configuration | [Fields, email and integrations](docs/configuration.en.md) · [Proxy pool](docs/proxy-pool.en.md) · [Experimental AdsPower integration](docs/adspower-cli.en.md) |
| Deployment and access | [Docker](docs/docker.en.md) · [WebUI login and reverse proxy](docs/webui-auth.en.md) |
| Data and recovery | [Results and pending files](docs/results.en.md) · [SQLite](docs/storage.md) · [Reauthentication](docs/reauthentication.en.md) |
| Support | [Health checks](docs/health-check.en.md) · [Troubleshooting](docs/troubleshooting.en.md) · [File a redacted issue](https://github.com/AaronL725/grok-register/issues) |
| Contributing | [Modules and tests](docs/development.en.md) · [Frontend development](frontend/README.md) |

Registration, SQLite persistence, TXT export and post-processing have separate outcomes. Check Accounts and History before trying to recover a result after an export warning.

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
