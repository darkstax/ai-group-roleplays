# AI Group Roleplays

基于 FastAPI、Vue 3 和 SQLite 的多人角色接力聊天应用。聊天、房间配置和用户 blob 为用户侧加密数据；角色卡与世界书是可去重的明文素材库，是否允许进入模型上下文由 `allow_relay` 控制。

## 本地开发

需要 Python 3.12、[uv](https://docs.astral.sh/uv/) 和 Node.js 20+。

```bash
cd /home/starl/ai-code/ai-group-roleplays
python3 tools/dev.py --install
```

应用默认运行在 `http://127.0.0.1:5173`，API 运行在 `http://127.0.0.1:8000`。该命令同时启用 FastAPI 自动重载和 Vite HMR；修改前后端代码都不需要重建容器。

也可只启动一侧；前端模式可代理到已运行的 API。端口已占用时会立即失败并提示对应参数，不会静默切换到错误地址。

```bash
python3 tools/dev.py --backend-only
python3 tools/dev.py --frontend-only --api-target http://127.0.0.1:8000
python3 tools/dev.py --backend-only --no-backend-reload
```

## 验证

```bash
uv run --with-requirements backend/requirements.txt python -m pytest -q backend/tests
cd frontend && npm ci && npm run build
cd frontend && npx playwright install chromium && npm run test:e2e:all
cd tools/deploy-frontend && npm ci && npm test && npm run typecheck
```

## Docker 部署

从示例创建本地 `.env` 并替换所有占位值。不要提交 `.env`。

```bash
docker compose up --build -d
```

容器使用 named volume 持久化 SQLite 数据和已部署前端。生产环境会校验 JWT 密钥、管理员主密钥、初始化 token、公开 origin 和 WebAuthn RP ID，缺失时拒绝启动。

发布前可运行隔离容器烟雾测试。脚本使用随机容器/卷名称，不访问现有 Compose 数据；验证镜像构建、非 root 启动、生产响应头、named volume 热部署、无重启生效、rollback 和启动崩溃恢复，并在结束后清理测试资源：

```bash
python3 tools/container_smoke.py
# 已有本地镜像时
python3 tools/container_smoke.py --skip-build --image ai-group-roleplays:container-smoke
```

前端卷挂载在 `/app/frontend`，活动版本位于其 `dist/` 子目录，使 `dist`、`dist.bak` 和部署锁处于同一文件系统并支持原子切换。旧版使用的 `frontend-dist:/app/frontend/dist` 卷不会被新版继续挂载；升级时执行 `docker compose up --build -d --force-recreate` 会创建新的 `frontend-data` 卷并从镜像初始化当前前端，确认运行正常后再按运维策略清理旧卷。

## 前端热部署

生产热部署与本地 HMR 是两条独立链路。生产服务器需要显式设置 `ENABLE_FRONTEND_DEPLOY_API=true` 并重新创建容器；这只开启 elevated admin 保护的前端上传、状态和回滚接口，不会开启 debug 终端或 raw SQL。

```bash
cd tools/deploy-frontend
npm ci
npm run build
node dist/cli.js full --server https://chat.example.com --key ~/.ssh/id_ed25519 --verify
node dist/cli.js doctor --server https://chat.example.com --key ~/.ssh/id_ed25519
node dist/cli.js status --server https://chat.example.com --key ~/.ssh/id_ed25519
node dist/cli.js rollback --server https://chat.example.com --key ~/.ssh/id_ed25519
```

频繁部署时可在项目根目录创建本地配置，之后直接运行 `node dist/cli.js full`。配置文件不会接收 JWT 或 SSH 密钥口令，避免长期凭据被误提交：

```powershell
Copy-Item deploy-frontend.config.example.json deploy-frontend.config.json
cd tools/deploy-frontend
npm run build
node dist/cli.js full
```

CLI 会自动发现项目根目录的 `deploy-frontend.config.json`；也可用 `--config <path>` 或 `DEPLOY_FRONTEND_CONFIG` 指定。命令行覆盖配置文件，`--no-config` 可临时忽略配置；相对 `dist`/`key` 路径按配置文件所在目录解析。部署前可运行 `node dist/cli.js --dry-run` 查看最终服务器、路径、验证策略和执行计划，输出不会包含 token。

`node dist/cli.js doctor` 是只读预检：检查本地 build 脚本/npm、现有 dist、token 或 SSH key、elevated 认证、部署 API 状态和公开 URL。它不会上传、回滚或重启；所有检查完成后统一返回结果，适合在首次配置或 CI 发布前运行。加 `--json` 可获得结构化报告。

已有 elevated JWT 时，优先通过环境变量或仅当前用户可读的文件传入，避免 token 出现在 shell 历史和进程参数中：

```bash
DEPLOY_FRONTEND_TOKEN="$TOKEN" node dist/cli.js status --server https://chat.example.com
node dist/cli.js rollback --server https://chat.example.com --token-file ~/.config/ai-group-roleplays/deploy.token
```

部署流程先在临时目录完整解包并校验，再切换活动目录；失败不会覆盖当前版本。每次成功部署保留上一版，可通过 `rollback` 交换恢复。服务端使用前端目录同级的跨进程文件锁串行化状态、上传与回滚，多 worker 共享本地卷时不会同时切换 active/previous；冲突返回可重试的 `409` 和 `Retry-After: 1`。CLI 会自动按 `Retry-After` 重试上传、状态和回滚，默认最多 5 次；可用 `--busy-attempts`、`--busy-interval-ms` 调整，其他业务 `409` 不会被误重试。如果进程在目录切换之间退出，下一次启动会在同一锁内恢复最后完整的 `.bak`，补全中断的 rollback，并清理未提交 staging/孤儿临时目录，不会猜测上线半成品。入口 `index.html` 与所有 SPA fallback 使用 no-store，保证部署后立即读取新资源指纹；Vite hashed assets 使用一年 immutable 缓存，API 响应统一 no-store。CLI 和服务端使用相同的确定性 SHA-256 `release_id`，并在上传响应和活动目录状态中与本地产物强制比对；任何不一致都会在公开验证前自动回滚。`full --verify` 会使用带缓存规避参数的公开 URL 最多验证 5 次；仍失败时自动回滚并再次验证上一版，且不会误报部署成功。可用 `--verify-attempts`、`--verify-interval-ms` 调整等待策略，或显式传入 `--no-rollback-on-verify-failure` 保留公开验证失败的版本用于排查。CLI 使用 ustar 安全编码长资源路径、为每次上传生成随机 multipart boundary，默认验证 HTTPS 证书，配置文件严格拒绝秘密字段，未知参数、未知配置键和缺少参数值都会直接失败。

完整接口、数据表、前端路由与命令清单位于 `docs/`。
