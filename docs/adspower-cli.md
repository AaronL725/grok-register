# AdsPower CLI 独立诊断预览

此预览仅提供本地只读前提检查，不启动 CLI，不调用 API，不操作浏览器环境，也不改变现有 Chromium、注册、重新认证或 CPA 流程。默认关闭，默认 Docker 镜像不增加任何依赖。

在 WebUI 配置中心的 AdsPower CLI 区域保存配置后，可以手动刷新本地诊断。仅检查服务端 PATH 中是否存在官方 CLI，以及环境变量 `ADS_API_KEY` 是否非空。不会返回密钥或可执行文件路径。密钥不要写入 JSON 或提交 GitHub。即使两项都存在，状态仍是“运行时连接未验证”。

- `adspower_enabled`：默认 false，仅启用诊断。
- `adspower_profile_limit`：默认 1，计划管理范围的正整数元数据，不创建、删除、分配或启动任何环境。
- `adspower_account_quota`：默认 null，未核实的会员容量；如经人工确认可填实际正整数，上限不得超过该值。不是并发数，也不是已使用数量。

官方运行时由管理员在独立环境中维护，参见 [官方文档](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD)。不要将运行时管理接口暴露到互联网。

## 未完成验收

真实会员权限、Linux AMD64 运行时与版本、独立容器连接、授权网页业务、真实环境目录和供应商限流均未验证。本预览不是完整接入，不声称已连接或可用于浏览器操作。常规 CI 不需要密钥。

## CI 验收范围

独立的 AdsPower diagnostics contract 工作流包含本地诊断契约测试，以及隔离的 Linux AMD64 / Node.js 22 npm 软件包安装检查。后者仅解析官方 npm latest 标签，安装此次解析的确切版本（禁用生命周期脚本），验证包版本和入口文件；不执行 CLI，不启动服务，不读取真实凭证，也不将软件包复制至项目镜像。常规 Tests 工作流覆盖 API、配置校验、React 契约与 Docker 默认关闭路径。上述检查通过仅证明对应软件包可安装、本地诊断契约有效，不等于浏览器内核、运行时初始化、独立容器兼容性或真实连接通过。项目不会在启用诊断时自动安装或更新供应商软件。
