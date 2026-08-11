# 设计文档：Windows 独立前端一键部署 CLI

日期：2026-05-31
状态：已实施并于 2026-07-14 更新接口契约

> 当前 CLI 默认使用独立的 `/api/admin/frontend` 部署 API，支持 `rollback`，不再要求生产环境开启 debug API。CLI 与服务端使用相同的 SHA-256 `release_id` 验证本地、解包和活动文件树；`full --verify` 带缓存规避和有界重试，失败时默认自动回滚并验证上一版。2026-07-16 起支持自动发现项目根目录 `deploy-frontend.config.json`、显式 `--config` 和 `DEPLOY_FRONTEND_CONFIG`，配置文件严格拒绝 JWT/口令字段，命令行可覆盖配置；同时提供只读 `doctor` 命令，在上传前聚合检查本地构建、凭据、部署 API 与公开 URL。服务端部署目录已迁入同一父卷，并加入跨进程锁与启动崩溃恢复；CLI 会按 Retry-After 自动重试短暂的部署锁冲突。以下内容保留为原始设计记录；当前命令以 `README.md` 和 `docs/dev-commands.json` 为准。

---

## 1. 目标

将 AI Group Roleplays 的前端热部署流程，收敛为一个 **Windows 下可单独运行的 CLI 工具**。

核心目标：

- 默认一条命令完成全流程
- 本地不依赖 Python 运行时
- 覆盖 `build → deploy → server status check`
- 默认不重启容器
- 同时保留显式参数控制能力

### 1.1 非目标

- 第一版不做 GUI
- 第一版不做 Linux/macOS 构建
- 第一版不默认自动重启容器
- 不替代后端/全栈 Docker 发布流程

---

## 2. 产品形态

### 2.1 最终产物

```text
tools/deploy-frontend.exe
```

- Windows 单文件 CLI
- Node SEA 打包
- 默认从项目根目录或当前工作目录推断 `frontend/dist`

### 2.2 默认命令

```bash
deploy-frontend.exe
```

等价于：

```bash
deploy-frontend.exe full --dist ./frontend/dist
```

### 2.3 默认行为

默认执行：

1. `npm run build`
2. SSH elevated admin 认证
3. 打包 `dist/` 为 `tar.gz`
4. 上传到 `/api/debug/frontend/upload`
5. 查询 `/api/debug/frontend/status`
6. 输出人类可读结果

默认不执行：

- `docker cp`
- `docker restart`
- 线上页面验证

---

## 3. 命令接口设计

### 3.1 命令结构

支持两种使用方式：

#### 默认全流程

```bash
deploy-frontend.exe
```

#### 显式全流程

```bash
deploy-frontend.exe full --dist ./frontend/dist
```

#### 子动作

```bash
deploy-frontend.exe build
deploy-frontend.exe deploy --dist ./frontend/dist
deploy-frontend.exe status
deploy-frontend.exe restart
deploy-frontend.exe verify
```

### 3.2 参数设计

#### 全局参数

- `--server`
  - 默认 `https://chat.example.com`
- `--key`
  - 默认 `~/.ssh/id_ed25519`
- `--token`
  - 直接使用已有 elevated admin JWT
- `--json`
  - 输出机器可读 JSON

#### full / deploy 参数

- `--dist`
  - 默认 `./frontend/dist`
- `--skip-build`
  - 跳过 `npm run build`

#### restart 参数

- `--container`
  - 默认 `ai-group-chat`
- `--remote-dist`
  - 默认 `/dockerData/ai-group-chat/frontend-dist`
- `--remote-target`
  - 默认 `/app/frontend/dist`

#### verify 参数

- `--verify-url`
  - 默认 `https://chat.example.com/`
- `--expect-status`
  - 默认 `200`

---

## 4. 核心流程设计

### 4.1 full 默认流程

```text
1. detectProjectRoot()
2. runBuild(distDir, {skip: false})
3. ensureDist(distDir)
4. elevatedToken = authWithSshKey()
5. uploadTarball(distDir, elevatedToken)
6. beforeStatus = previousStatus (可选)
7. afterStatus = getFrontendStatus(elevatedToken)
8. printSummary(afterStatus)
```

### 4.2 单动作流程

#### build

```text
- 检测 package.json
- 执行 npm run build
- 校验 dist/index.html 存在
```

#### deploy

```text
- 校验 dist/index.html 存在
- tar.gz 打包
- 调用 /api/debug/frontend/upload
- 调用 /api/debug/frontend/status
- 输出结果
```

#### status

```text
- 调用 /api/debug/frontend/status
- 输出 file_count / total_size_mb / last_modified / index.html 存在性
```

#### restart

```text
ssh root@<server-ip> "docker cp .../. container:/app/frontend/dist && docker restart container"
```

#### verify

```text
HTTP GET --verify-url
校验返回码是否等于 --expect-status
```

---

## 5. 服务端接口依赖

### 5.1 已有接口

本设计复用现有后端接口：

- `PUT /api/debug/frontend/upload`
- `GET /api/debug/frontend/status`
- SSH debug terminal（用于未来可选诊断）

### 5.2 认证来源

复用现有 SSH challenge-response 机制：

1. 读取本地 SSH 公钥指纹
2. 请求 `/api/auth/ssh/challenge`
3. 用本地私钥签名
4. 请求 `/api/auth/ssh/verify`
5. 获取 elevated admin JWT

### 5.3 关键行为约定

- 上传目标为服务端当前 `_get_frontend_dist()`
- 若 `FRONTEND_DIST` 被覆盖，CLI 仍按同一 API 行为工作
- CLI 不直接猜服务端目录，只依赖 `/api/debug/frontend/status` 返回结果

---

## 6. 校验设计

### 6.1 上传成功校验

- HTTP 200
- 响应中包含：
  - `file_count`
  - `size_mb`

### 6.2 状态校验

通过 `/api/debug/frontend/status` 校验：

- `file_count >= 1`
- `index.html` 出现在 `files` 列表中
- `last_modified` 可读
- `total_size_mb` 合理

### 6.3 可选生效校验

仅在显式 `--verify` 时执行：

- 请求线上首页
- 验证 HTTP 状态码

---

## 7. 输出规范设计

### 7.1 默认模式

```text
[build] start
[build] ok
[auth] elevated admin token ok
[upload] ok (34 files, 5.1 MB)
[status] file_count=34, total_size_mb=5.10, last_modified=2026-05-31T12:00:00Z
[done] frontend deployed
```

### 7.2 跳过步骤

```text
[build] skipped
```

```text
[restart] skipped
```

```text
[verify] skipped
```

### 7.3 JSON 模式

`--json` 输出结构化结果：

```json
{
  "build": { "status": "ok", "skipped": false },
  "auth": { "status": "ok" },
  "upload": { "status": "ok", "file_count": 34, "size_mb": 5.1 },
  "status": { "file_count": 34, "total_size_mb": 5.1, "last_modified": "2026-05-31T12:00:00Z" },
  "restart": { "status": "skipped" },
  "verify": { "status": "skipped" }
}
```

---

## 8. 错误处理设计

### 8.1 必须捕获并翻译为可读提示的错误

- `dist` 目录不存在
- `dist/index.html` 不存在
- `npm run build` 失败
- SSH 公钥或私钥缺失
- SSH 认证失败
- 服务端返回非 JSON
- 上传失败
- `/api/debug/frontend/status` 失败
- `ssh` 命令不存在
- `docker cp` / `docker restart` 失败
- 验证页面返回非 200

### 8.2 错误输出规范

```text
[error] dist/index.html not found
```

```text
[error] ssh auth failed
```

```text
[error] restart failed (exit code 1)
```

CLI 应直接退出并返回非零状态码，不打印原始堆栈给普通用户。

---

## 9. Windows 适配设计

### 9.1 优先适配点

- UTF-8 输出兼容
- 中文路径兼容
- `~/.ssh/id_ed25519` 展开为 `%USERPROFILE%\.ssh\id_ed25519`
- `npm`、`ssh`、`docker` 在 Windows 下的调用方式
- PowerShell / CMD 两种终端都可用

### 9.2 默认命令调用策略

- `npm run build`
  - 直接 `spawn('npm', ['run', 'build'])`
- `ssh ...`
  - 直接调用系统 `ssh.exe`
- 不绑定 Git Bash

---

## 10. 打包与分发设计

### 10.1 技术选型

- Node.js
- SEA（Single Executable Application）
- Windows x64 `.exe`

### 10.2 构建产物

初始只产出：

```text
tools/deploy-frontend.exe
```

### 10.3 源码结构建议

建议新建一个独立 CLI 源码目录：

```text
tools/deploy-frontend/
  src/
    index.ts
    commands/
      full.ts
      build.ts
      deploy.ts
      status.ts
      restart.ts
      verify.ts
    services/
      auth.ts
      buildRunner.ts
      deployClient.ts
      statusClient.ts
      restartRunner.ts
      verifier.ts
    utils/
      ssh.ts
      http.ts
      tar.ts
      log.ts
  package.json
  tsconfig.json
```

最终编译并打包为：

```text
tools/deploy-frontend.exe
```

---

## 11. 与现有工具的关系

### 11.1 继承关系

新 CLI 应继承现有设计思路：

- `tools/frontend_deploy.py`：热部署链路
- `tools/ssh_debug.py`：SSH 认证链路
- `backend/app/routers/debug.py`：前端 upload/status API

### 11.2 替代关系

新 CLI 将替代日常前端热部署时手动执行：

```bash
python tools/frontend_deploy.py deploy --dist ./frontend/dist
```

并合并为一条 Windows 原生可执行命令。

### 11.3 不替代内容

不替代：

- `docker compose build`
- 全栈镜像发布
- Nginx/EdgeOne 维护

---

## 12. 实施顺序

### Phase 1

实现最小可用 CLI：

- `full`
- `build`
- `deploy`
- `status`
- `--dist`
- `--skip-build`
- `--json`

### Phase 2

增加可控运维动作：

- `restart`
- `verify`
- `--container`
- `--verify-url`

### Phase 3

打磨产品化体验：

- 默认输出更清晰
- 失败信息更明确
- 可选 `--open`
- 可选自动打印最终 URL

---

## 13. 验收标准

### 13.1 功能验收

- 默认运行 `deploy-frontend.exe` 可完成：
  - build
  - upload
  - status 校验
- `--skip-build` 可跳过 build
- `--json` 可输出结构化结果
- `restart` 可选执行
- `verify` 可选执行

### 13.2 可靠性验收

- `dist` 缺失时有清晰报错
- SSH 认证失败时有清晰报错
- 上传失败时有清晰报错
- 非零退出码可被 shell 检测

### 13.3 体验验收

- 普通开发者看输出就能知道当前卡在哪一步
- 不需要读源码就能理解失败原因

---

## 14. 风险与约束

### 14.1 主要风险

- 服务端 `FRONTEND_DIST` 被覆盖后，upload 和实际生效路径可能不一致
- Windows 上 `ssh` / `docker` 环境差异
- SEA 打包体积与构建复杂度

### 14.2 风险缓解

- 以 `/api/debug/frontend/status` 作为唯一真实状态来源
- `restart` 默认关闭，避免误停服
- Phase 1 先验证核心链路，再逐步增加 restart / verify
