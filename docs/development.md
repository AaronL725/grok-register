# 开发与测试

[项目首页](../README.md) · [English](development.en.md)

## 从哪里开始读代码

| 变更范围 | 入口与约束 |
| --- | --- |
| 配置 | [app_config.py](../app_config.py) 将结构校验与运行前校验分开。增删字段时同步模板与界面 |
| 操作入口 | [GUI 与 CLI](../grok_register_ttk.py) 和 [Web API](../web/server.py) 共用任务逻辑。WebUI 在 [App.tsx](../frontend/src/app/App.tsx) 管理页面与状态 |
| 浏览器与任务 | [流程](../registration_flow.py) 判定阶段和结果，[并发协调](../registration_parallel.py) 管理工作线程。提交结果不确定时保留诊断 |
| 数据 | [持久化](../storage/account_service.py) 先写 SQLite，再导出 TXT。[历史导入](../storage/legacy_import.py) 负责旧文件，迁移见 [database.py](../storage/database.py) |
| 访问边界 | [会话](../web/auth.py) 与 [请求校验](../web/server.py) 配合使用。修改接口时同步 [前端类型](../frontend/src/lib/api.ts) |

## 提交前检查

从仓库根目录，在已激活的 Python 虚拟环境执行：

```bash
python -m pip install -r requirements-web.txt pytest
python -m pytest -q tests/test_documentation_contracts.py
python -m pytest -q
```

[CI](../.github/workflows/tests.yml) 覆盖 Python 3.9、3.13、前端构建、跨浏览器检查和 Docker。Linux 无显示器时，GUI 布局测试使用 Xvfb。前端命令见[开发说明](../frontend/README.zh.md)。测试使用隔离数据，提交前检查差异中是否含真实凭据、个人数据或截图。

## 命令行约定

`cli`、`--cli` 和 `start` 都会进入交互模式。只有在提示符输入 `start` 才执行任务。`check` 和 `health-check` 用于检查依赖。普通 pending 的恢复范围见[结果说明](results.md)。
