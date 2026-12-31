# SQLite 存储与旧文件兼容

[项目首页](../README.md) · [English](storage.md)

默认数据库是 `./data/grok-register.sqlite3`，由 `config.json` 的 `database_path` 指定。Docker 模板使用 `/app/data/grok-register.sqlite3`。数据库、导出文件和诊断截图都可能含有敏感内容。

## 先判断数据是否已保存

1. 新记录先提交到 SQLite，再写兼容 TXT。若只出现 TXT 导出警告，请先在账号管理页核对记录。
2. 如果数据库写入失败，请查看[普通 pending 与隔离队列](results.md)。恢复命令处理 TXT 文件，不能替代数据库备份。
3. 认证、CPA、Grok2API 本地与远端结果分别记录。后处理失败不会撤销已提交的账号。旧记录缺少的结果为 `unknown`，新记录未请求的集成为 `not_requested`。

## 备份与升级

存储层使用 Python 内置的 `sqlite3`，启用外键、WAL 和 30 秒忙等待。迁移版本由 `PRAGMA user_version` 管理。程序拒绝打开比自身更新的数据库版本。

备份或还原目录前，停止所有读写数据库的进程。保留同一时点的数据库和 WAL，不要混用不同备份中的文件。另行备份卷外自定义路径。容器操作见 [Docker 备份](docker.md)。

## 表与标识

| 表 | 用途 |
| --- | --- |
| `accounts` | 凭据、来源、状态、关联批次和时间 |
| `account_id_sequence` | 从版本 8 起，在插入事务中分配账号 ID，已删除的 ID 不复用 |
| `registration_runs` | 批次统计、未保存数量、取消状态、错误与配置快照 |
| `registration_attempts` | 每次尝试的阶段、结果、失败分类、堆栈与截图路径 |
| `account_artifacts` | 关联文件路径 |
| `legacy_imports` | 旧文件的导入进度 |
| `account_tombstones` | 避免删除的账号被旧文件重新导入 |
| `job_runs`、`job_accounts` | [重新认证](reauthentication.md)任务及逐账号结果 |

邮箱地址不区分大小写，SSO 按原值匹配。两者共同标识一个账号。相同身份再次通过原生流程保存时，会更新最近批次和来源。实现见 [database.py](../storage/database.py)。

## 旧文件导入

[导入模块](../storage/legacy_import.py) 支持 TXT、pending JSONL 和目录增量扫描。WebUI 首次访问账号数据库时会导入旧文件，任务引擎也会在批次开始前扫描输出目录。

导入器持锁读取，不改动原文件。文件大小与纳秒修改时间都未改变时可以跳过。不可读、编码无效或锁冲突的文件会单独报告，后续扫描可重试。旧 TXT 没有邮箱来源信息，导入时不会套用当前提供商。显式删除后会记录身份摘要，防止旧文件恢复该记录。

## 账号与历史接口

`GET /api/accounts` 返回分页列表和 `database_id`。读取详情、删除、导出和启动重新认证时需携带当前列表的 `database_id` 查询参数。重启服务或替换数据库文件会使旧标识失效。若因标识不匹配返回 409，重新加载列表并核对选择，尤其是在删除前。

| 接口 | 用途 |
| --- | --- |
| `GET /api/accounts/{id}` | 账号详情、关联文件与尝试记录 |
| `DELETE /api/accounts/{id}`、`DELETE /api/accounts` | 单条或批量删除 |
| `POST /api/accounts/export` | 导出旧版 TXT |
| `GET /api/stats` | 账号状态与成功率 |
| `GET /api/jobs/history` | 分页查询批次 |
| `GET /api/jobs/history/{run_id}/attempts` | 查询尝试及诊断信息 |
| `GET /api/jobs/history/{run_id}/attempts/{attempt_id}/screenshot` | 同源预览诊断目录中的 PNG |

注册失败或重试时，浏览器清理前会尝试截图，保存到数据库旁的 `diagnostics/registration/`。截图失败不会覆盖原始任务结果。列表省略密码和 SSO，但详情、堆栈、截图及导出仍需保密。

## 邮箱文件版本冲突

`GET /api/mailboxes/outlook` 返回文件的 `version`，文件缺失时也会返回版本。不可读时响应中包含 `load_error`，空白草稿不代表原文件为空。`PUT /api/mailboxes/outlook` 缺少版本或版本过期会返回 409。先保留草稿，再加载并核对新版本。要编辑另一个已有文件，请先保存设置中的路径，再重新加载编辑器。
