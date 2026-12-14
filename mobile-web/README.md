# TongyuFramework 移动端 Web

移动端前端使用 Vue、Vite、TypeScript 和 Vant，登录、会话、聊天和专家功能通过 Brain API 提供。以下前端命令从仓库根目录下的 `mobile-web/` 执行。

## 本地运行

推荐使用 Node.js 24 和 pnpm 11。项目通过 `pnpm-lock.yaml` 锁定依赖版本。

```sh
cd mobile-web
pnpm install --frozen-lockfile
pnpm dev
```

打开终端显示的地址，默认是 [http://localhost:5173](http://localhost:5173)。Vite 默认将 API 请求转发到 `vite.config.ts` 中配置的 Brain 服务。该服务可访问时，直接启动前端即可联调。

手机联调时运行 `pnpm dev --host 0.0.0.0`，让手机和开发电脑连接同一局域网，用手机打开终端显示的 Network 地址。访问失败时，检查开发电脑的防火墙是否允许该端口的入站连接。

## 配置 API 地址

浏览器统一向页面所在域名的 `/api` 发请求，入口在 [src/api/client.ts](src/api/client.ts)。当前代码没有定义 `VITE_API_BASE_URL`，修改 `.env` 里的同名变量不会切换后端。

| 环境 | 修改位置 | 配置方式 |
| --- | --- | --- |
| 本地开发和构建预览 | [vite.config.ts](vite.config.ts) 中的 `server.proxy['/api']` | 填 Brain 的协议、主机名和端口，保存后重启 Vite。预览默认沿用开发代理。 |
| 生产部署 | Nginx 或部署平台的反向代理 | 将站点的 `/api/*` 转发给目标 Brain，保留 `/api` 前缀。更换后端时更新网关配置即可。 |

例如，使用本地开发 Brain 时，将下面的配置合入 `vite.config.ts`，其余插件配置照常保留。

```ts
server: {
  proxy: {
    '/api': 'http://127.0.0.1:18761',
  },
},
```

在仓库根目录运行 `dev_server.bat` 启动本地 Brain。首次使用时，按[主项目 README](../README.md) 安装 Brain 依赖。服务启动后可访问 [http://127.0.0.1:18761/api/health](http://127.0.0.1:18761/api/health) 检查状态。切换到本地 Brain 后，请使用该环境的账号登录。

代理目标只填写服务地址，例如 `http://127.0.0.1:18761`。请求路径已经包含 `/api`，如 `/api/auth/login` 和 `/api/chat/stream`。

## 打包和预览

```sh
pnpm build
pnpm preview
```

`pnpm build` 先执行 TypeScript 类型检查，再生成 `dist/`。预览默认地址为 [http://localhost:4173](http://localhost:4173)，以终端输出为准。`pnpm preview` 用于本地检查构建产物，线上通过静态站点服务提供页面。

## 部署

1. 执行 `pnpm install --frozen-lockfile` 和 `pnpm build`。
2. 将 `dist/` 内的全部文件上传到站点目录，例如 `/var/www/tongyu-mobile`，使 `index.html` 位于该目录下。
3. 在站点上配置静态文件服务和同域 `/api/` 反向代理，确认部署服务器可以访问目标 Brain。生产域名通过 HTTPS 提供页面和 API。
4. 应用配置后，检查站点首页和 `/api/health`。登录后打开专家列表并发送一条聊天消息，确认回复能逐段出现。

默认部署在域名根目录。前端使用 Hash 路由，例如 `/#/chat`，刷新时静态服务器只需提供对应的 `index.html`。如部署到 `/mobile/`，可执行 `pnpm build --base=/mobile/`，并让站点在 `/mobile/` 提供构建产物。浏览器仍请求域名根目录下的 `/api/`。

### Nginx 配置示例

把以下指令放入目标站点的 `server` 块。示例假设生产 Brain 运行在 Nginx 同一台机器的 `127.0.0.1:18760`，部署时填写实际地址。

```nginx
root /var/www/tongyu-mobile;
index index.html;

location / {
    try_files $uri $uri/ =404;
}

location /api/ {
    proxy_pass http://127.0.0.1:18760;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 300s;
}
```

`proxy_pass` 只写上游地址，保留浏览器请求中的 `/api/` 路径。如果上游使用 HTTPS 域名，将地址换成实际的 `https://域名:端口`，并启用 `proxy_ssl_server_name on;`。聊天接口 `POST /api/chat/stream` 使用 SSE，关闭代理响应缓冲后，浏览器可以在生成过程中接收内容。站点前面还有 CDN 或网关时，也应确认它支持流式转发。

保存配置后执行 `sudo nginx -t`，检查通过后执行 `sudo nginx -s reload`。

## 常见问题

| 现象 | 排查方式 |
| --- | --- |
| 页面能打开，接口返回 404 或 HTML | 检查 `/api/` 代理是否生效，以及上游是否收到完整的 `/api/...` 路径。 |
| 接口返回 502 | 从 Nginx 所在机器检查 Brain 的地址、端口和 `/api/health`。 |
| 聊天回复在结束时一次性出现 | 检查 Nginx、CDN 和网关是否对 SSE 响应开启了缓冲。 |
| 子目录部署后静态资源 404 | 确认构建时的 `--base` 与部署路径一致，并完整上传 `dist/`。 |
