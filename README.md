<div align="center">

[![Grok Register — GUI, CLI and WebUI registration automation toolkit](assets/banner.png)](https://github.com/AaronL725/grok-register)

<p><strong>简体中文</strong> | <a href="README.en.md">English</a></p>

Grok Register 使用 Python 和 Chromium 自动化测试 Grok 注册流程。桌面、命令行和本地 Web 控制台共用配置与 SQLite 数据库。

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

**[快速开始](#快速开始) · [配置参考](docs/configuration.md) · [排查问题](docs/troubleshooting.md) · [开发指南](docs/development.md)**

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

## 快速开始

只想打开控制台，先选 Docker。需要桌面窗口、离线检查或修改源码，请选本地 Python 环境。两条路径任选其一。

### Docker 控制台

在已安装 Docker Compose v2 的 AMD64 主机上，从仓库根目录运行：

```bash
docker compose up -d --build
docker compose ps
```

等待 `app` 健康检查通过，打开 [本机控制台](http://127.0.0.1:8092)。首次启动会初始化配置卷。停止时用 `docker compose down` 保留数据，`-v` 会删除命名卷。详见 [部署与备份](docs/docker.md)。

### 本地 Python 环境

安装 Python 3.9+ 和 Chrome 或 Chromium。桌面界面还需要 Tkinter。克隆仓库后，在项目根目录创建虚拟环境：

```bash
git clone https://github.com/AaronL725/grok-register.git
cd grok-register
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

### 首次配置

默认读取仓库根目录的 `config.json`，可用 `GROK_REGISTER_CONFIG_FILE` 指向其他文件。没有文件时程序使用默认值。可先打开界面，再填写所需配置。[完整模板](config.example.json) 包含占位值，请勿覆盖已有配置。Docker 使用[独立模板](config.docker.example.json)和数据卷。

> [!IMPORTANT]
> CPA/OIDC 导出默认开启。若不需要，在运行前将 `cpa_export_enabled` 设为 `false`。配置、数据库、导出文件和失败截图可能包含凭据，请勿提交或公开。请勿同时从多个入口启动任务。

## 使用指南

| 主题 | 文档 |
| --- | --- |
| 配置 | [字段、邮箱和可选集成](docs/configuration.md) · [代理池](docs/proxy-pool.md) · [AdsPower 实验性集成](docs/adspower-cli.md) |
| 部署与访问 | [Docker](docs/docker.md) · [WebUI 登录与反向代理](docs/webui-auth.md) |
| 数据与恢复 | [保存结果与 pending](docs/results.md) · [SQLite](docs/storage.zh.md) · [重新认证](docs/reauthentication.md) |
| 排查与反馈 | [健康检查](docs/health-check.md) · [常见问题](docs/troubleshooting.md) · [提交已脱敏的 Issue](https://github.com/AaronL725/grok-register/issues) |
| 参与开发 | [模块与测试](docs/development.md) · [前端开发](frontend/README.zh.md) |

注册、写入 SQLite、导出 TXT 和后处理分别记录结果。看到导出警告时，先核对账号管理和任务历史，再决定是否需要恢复。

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
