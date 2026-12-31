# 故障排查

[项目首页](../README.md) · [English](troubleshooting.en.md)

## 控制台打不开

1. 先确认服务进程是否仍在运行。Docker 用户可查看 `docker compose ps` 和 `docker compose logs --tail=50 app`。
2. 用浏览器访问 [本机健康端点](http://127.0.0.1:8092/health)。返回 `{"ok":true}` 只表示 API 有响应。
3. 如果首页返回 503 并提示缺少构建文件，按[前端指南](../frontend/README.zh.md)重新构建。如果提示鉴权配置错误，检查[登录设置](webui-auth.md)。
4. 页面可用后再运行[静态检查](health-check.md)。反馈问题时附上系统、版本、入口和已脱敏错误，勿上传数据库、配置、Cookie 或完整日志。

## 数据库切换后显示 409

重新加载账号列表，核对当前数据库和所选记录。不要直接重放旧的删除请求。若冲突来自邮箱文件编辑器，先保留未保存内容，再重新加载最新版本。见[存储说明](storage.zh.md)。

## CLI 为什么仍然打开浏览器？

CLI 只是不启动 Tk GUI。注册页交互、验证码提交和 SSO cookie 获取仍依赖真实 Chromium / Chrome。

## GUI 无法启动怎么办？

确认 Python 环境包含 Tkinter。Linux 发行版可能需要单独安装 `python3-tk`。也可以改用 CLI 或 WebUI。

## 为什么高级协议节点显示 unavailable？

VLESS / VMess / Trojan / Hysteria2 / TUIC / Shadowsocks 需要本地 sing-box。默认从系统 `PATH` 查找，也可以在 WebUI / `config.json` 设置 `proxy_singbox_path`。HTTP/HTTPS/SOCKS 不受影响。

## 为什么某些 V2Ray 订阅节点会被跳过？

WebUI 会显示订阅协议数量和解析错误。无法映射的 transport 或无效 URI 会只跳过对应节点，不影响同一订阅里的其他有效节点。详细映射范围见 [`docs/proxy-pool.md`](proxy-pool.md)。

## 为什么配置文件不完整时 GUI / WebUI 仍能打开？

配置保存和运行校验分开。界面允许先打开并编辑配置，开始注册时才检查当前启用服务所需字段。

## 注册成功后 grok2api 或 CPA 失败怎么办？

账号本身仍然属于成功。此类错误只计入“后处理警告”。

## NSFW 开启失败会丢失账号吗？

不会。NSFW 是可选步骤，失败后仍会继续保存账号。

## 代理池为什么显示用户名和密码？

当前 WebUI 按个人部署场景设计，会显示完整代理节点和认证信息。不要把 WebUI 暴露到不受信任的网络环境。

## 如何查看代理池更详细的参数？

参见 [`docs/proxy-pool.md`](proxy-pool.md)。

## 为什么账号会进入 pending？

普通 `accounts_*.txt.pending.jsonl` 记录的是已注册但主结果文件写入失败的账号，可用 `retry-pending` 恢复，不需要重新注册。如果该文件也无法写入，程序会记录错误并停止下游发布，无法通过此命令恢复。

如果是 `<sso_risk_rejected_file>.pending.jsonl`，则表示账号已经明确命中风控，但主隔离文件写入失败。这是独立 risk pending，不能使用普通 `retry-pending`。
