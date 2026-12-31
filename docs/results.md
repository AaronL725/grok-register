# 输出与 pending 恢复

[项目首页](../README.md) · [English](results.en.md)

## 先判断哪一步失败

| 现象 | 应对 |
| --- | --- |
| SQLite 已提交，旧版 TXT 写入失败 | 账号已保存。核对数据库记录和导出目录权限，无需重复注册 |
| 主保存失败，普通 pending 写入成功 | 先备份队列。下方命令恢复的是 TXT，后续导入由旧文件扫描完成 |
| 主保存和队列都失败 | 停止下游发布。检查磁盘空间、写权限与任务日志，不能恢复从未入队的记录 |
| 隔离文件写入失败 | 保留独立的 risk pending，切勿混入普通队列 |
| CPA 或 Grok2API 警告 | 单独查看集成结果，不会撤销已提交的账号 |

> 明确命中风控时，结果进入隔离路径并跳过下游集成。请求失败或缺少风控字段时，程序可能记录诊断后继续保存。仅凭记录已保存，无法断定筛查成功。

## 文件位置

[SQLite 存储](storage.zh.md) 是主记录。默认路径为 `./data/grok-register.sqlite3`，注册诊断截图放在数据库旁的 `diagnostics/registration/`。Docker 的卷路径见[部署文档](docker.md)。

| 文件 / 目录 | 内容 |
| --- | --- |
| `accounts_*.txt` | 已成功保存的账号、密码和 SSO token |
| `<sso_risk_rejected_file>` | 被 `botFlagSource=1/2` 或 `policy=deny` 隔离的 SSO；默认 `./sso_risk_rejected.txt` |
| `mail_credentials.txt` | 注册过程中创建的临时邮箱地址与邮箱凭据；邮箱创建后会在提交注册前提前持久化，因此可能包含后续失败、重试或结果不确定 attempt 的记录 |
| `accounts_*.txt.pending.jsonl` | 主保存失败后的恢复队列；成功入队后可用 `retry-pending` 恢复 |
| `<sso_risk_rejected_file>.pending.jsonl` | 风控账号写入主隔离文件失败后的独立 risk pending；不要使用普通 `retry-pending` 恢复 |
| `<grok2api_local_token_file>` | 可选 grok2api 本地 token 池；留空时默认项目目录下 `data/token.json`；旧版根目录 `token.json` 会在首次写入时自动迁移 |
| `<cpa_auth_dir>/xai-*.json` | 可选 CPA xAI OIDC 凭证；默认目录 `./cpa_auths` |
| `<cpa_auth_dir>/cpa_auth_failed.txt` | CPA 导出失败记录 |
| `screenshots/` | CPA 浏览器失败调试截图 |

## 恢复 pending

```bash
python grok_register_ttk.py retry-pending <pending文件> [输出文件]
```

恢复过程使用文件锁、去重和原子替换，重复执行不会重复写入已经恢复成功的同一账号。

> `retry-pending` **只用于普通账号结果 pending**（例如 `accounts_*.txt.pending.jsonl`），不适用于 `<sso_risk_rejected_file>.pending.jsonl`。风控 risk pending 是独立隔离队列，成功恢复后应进入配置的 `sso_risk_rejected_file`；当前没有对应的 CLI 子命令，内部恢复入口为 `sso_risk.retry_sso_risk_pending_file()`。
