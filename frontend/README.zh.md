# WebUI 构建与开发

[项目首页](../README.md) · [English](README.md)

React 19、TypeScript 和 Vite 生成 `frontend/dist`，FastAPI 提供静态页面与 API。Docker 镜像已包含构建结果。

## 从源码运行

需要 Node.js 22.12+ 和已激活的 Python 虚拟环境。从仓库根目录执行：

```bash
python -m pip install -r requirements-web.txt
cd frontend
npm install
npm test
npm run build
cd ..
python -m web.server
```

打开 [本机控制台](http://127.0.0.1:8092)。构建命令已包含类型检查。若首页返回 503 并提示缺少构建产物，确认 `frontend/dist/index.html` 已生成。单独访问 `/health` 不能检查前端文件。

## 本地开发

完成安装后，在仓库根目录的终端 A 运行 `python -m web.server`，终端 B 进入 `frontend` 执行 `npm run dev`。访问 [Vite 开发页面](http://127.0.0.1:5173)，[开发代理](vite.config.ts) 将 API 请求转发到 8092。直接访问 8092 看到的是上一次构建的页面。

## 修改后验证

- 在 `frontend` 执行 `npm test` 和 `npm run build`。单独检查类型可执行 `npm run typecheck`。
- 页面状态见 [App.tsx](src/app/App.tsx)，请求与类型见 [api.ts](src/lib/api.ts)，主题、移动端断点和减少动画偏好见 [styles.css](src/styles.css)。
- 检查七个页面的中英文、深浅色、键盘焦点、窄屏导航和表格滚动。核对本地查询失败时不会把旧记录当作当前结果。
- [CI](../.github/workflows/tests.yml) 使用隔离数据运行 Chromium、Firefox 与 WebKit 检查。截图供人工复核，WebKit 结果不能替代真实 Safari 验收。勿将含真实账号的界面截图提交到仓库。

部署前请检查 [WebUI 登录与访问控制](../docs/webui-auth.md)。
