# AI Group Roleplays 全代码审计

审计日期：2026-07-12

范围：后端 FastAPI、前端 Vue/Vite、部署配置、项目文档、测试结构、`code-review-graph` 图谱覆盖的关键执行流。

## 方法

- 先按项目要求使用 `code-review-graph` 获取架构概览、热点节点、影响半径和受影响执行流。
- 再定向阅读后端高风险路由、认证/加密/数据库/接力引擎、前端状态管理、Docker 配置和项目文档。
- 未修改业务代码。

## 总体结论

当前代码存在多处生产高风险问题，建议先修复再暴露公网。最优先的问题集中在恢复密钥重置、未认证 SSRF、生产常驻 debug 面、默认 secret 不阻断、以及安全模型与实现不一致。

## 修复状态（2026-07-16）

以下问题已修复并通过回归验证：

- 后端全量测试：`uv run --with-requirements backend/requirements.txt python -m pytest -q backend/tests` → `103 passed`（2026-07-16）
- 前端浏览器烟雾测试：`cd frontend && npm run test:e2e` → `18 passed`（2026-07-16）
- 真实后端浏览器集成测试：`cd frontend && npm run test:e2e:integration` → `1 passed`，覆盖隔离 SQLite 下的首次设置、登录、角色/房间/消息持久化、TOTP 异因子提权和账户恢复边界。
- 前端部署 CLI：`npm test && npm run typecheck && npm audit --audit-level=high` → `83 passed`、类型检查通过、`0 vulnerabilities`。
- 前端按需导入后最大 JS 从 766.72 kB 降至 86.00 kB，入口 CSS 从 383.37 kB 降至 48.76 kB，构建不再产生 chunk size warning。
- 已登录路由守卫会实际恢复并验证 Web Crypto 密钥，直接刷新房间设置不再以空密钥进入。
- `tools/dev.py` 支持联合/单侧启动、严格端口预检、自定义 API 代理目标和异常退出诊断。
- 首次管理员设置与普通注册统一要求 8–128 位密码；前端在密钥派生前拦截，通用 API 层可读化 FastAPI `422 detail[]`。
- 账户恢复前端统一要求 8–128 位新密码，明确提示房间/消息与登录方式会被清除、角色卡/世界书仍保留，并创建与注册一致的标准空加密 blob。
- refresh token 轮换保留原始 `auth_method`，不会在静默刷新后把密码会话错误标记为 `refresh` 并绕过异因子提权；用户和邀请码管理共用认证器感知的提权对话框。
- 首次设置、注册、密码/TOTP/Passkey 登录和修改密码统一签发服务端跟踪的 refresh session；注册/首次设置前端立即持久化 refresh token，Passkey 登录会正确持久化验证器 `sign_count`。
- SSE 解析已抽为异步生成器，覆盖 CRLF、Unicode 跨分块、多 data 行、EOF 尾事件和提前取消。
- 前端部署 tar 使用 ustar 路径字段，拒绝静默截断；multipart boundary 随机生成，并支持 `DEPLOY_FRONTEND_TOKEN`/`--token-file` 避免 JWT 暴露在 argv。
- `full --verify` 使用随机缓存规避参数和有界重试；验证失败自动回滚并再次验证上一版，回滚失败不会被“frontend deployed”成功日志掩盖。
- 部署 API 和 CLI 使用跨 Python/TypeScript 一致的确定性 SHA-256 `release_id`；本地产物、upload 解包结果和活动 status 任一不一致都会在公开验证前自动回滚。
- 热部署 CLI 支持项目配置自动发现、`--config` 和 `DEPLOY_FRONTEND_CONFIG`，相对路径按配置目录解析；命令行可覆盖配置，解析器拒绝 JWT/口令字段、未知键和错误类型。
- 热部署 CLI 提供只读 `doctor`，在上传前聚合检查构建工具、dist、认证、部署 API 和公开 URL；集成测试证明 token 路径只发送状态与公开页面 GET，不会触发上传、回滚或重启。
- 部署服务用前端目录同级的操作系统文件锁保护 status/upload/rollback，覆盖共享本地卷上的多 worker/进程；锁竞争统一返回可重试的 `409` 与 `Retry-After: 1`，避免 active/previous 并发切换。
- Compose 前端卷从不可重命名的 `/app/frontend/dist` 挂载点调整为 `/app/frontend` 父目录；首次无 dist 启动会返回 503，热部署创建文件后同一进程立即提供 SPA，无需重启容器。
- 应用启动时会在跨进程锁内修复中断的 deploy/rollback：恢复最后完整版本、保留反向回滚能力并清理未提交 staging/无效备份，容器在目录切换中被终止后可自愈。
- CLI 对明确的 deployment busy `409` 自动遵循 `Retry-After` 做有界重试，覆盖 upload/status/rollback/doctor；其他业务冲突立即返回，达到次数上限后保留原始错误。
- SPA 入口与 fallback 禁止缓存、hashed assets 长期 immutable、API 全部 no-store；生产响应加入 CSP/HSTS/frame/nosniff/COOP/Permissions-Policy，降低旧入口缓存和 XSS/嵌入风险。
- 两个 Dockerfile 的 BuildKit `--check` 无警告，真实多阶段生产镜像构建成功；隔离 named volume 容器验证非 root 启动、无重启热部署、rollback 和进程中断后的启动自愈。
- `tools/container_smoke.py` 将上述容器验收固化为单命令，使用随机资源名并默认清理，不访问现有 Compose 容器或数据卷。
- 前端构建：`cd frontend && npm run build` → 通过
- 前端依赖审计：`npm audit --audit-level=high` → `0 vulnerabilities`
- `git diff --check` → 通过

已完成的主要修复：

- `/api/admin/users/{user_id}/reset-with-recovery` 已要求 elevated admin。
- `/api/providers/models` 已要求登录，并加入 scheme/DNS/IP SSRF 防护。
- 生产环境默认/空 `SECRET_KEY`、空 `ADMIN_MASTER_KEY` 会拒绝启动。
- `/api/debug` 默认不注册，生产环境禁止启用；tar 上传已改为安全解包，拒绝 symlink/hardlink/device/fifo/sparse。
- refresh token 已加入 `jti/family/version`、服务端 `refresh_tokens` 状态表、轮换、复用检测和 `/api/auth/logout` family 撤销。
- access/refresh token 已加入用户级 `auth_version`；账户恢复和修改密码会立即撤销旧 access token，refresh token 也不能再作为 API bearer。
- WebAuthn 生产环境必须配置 `PUBLIC_ORIGIN` 和 `WEBAUTHN_RP_ID`，不依赖代理请求头推导。
- setup token 生产环境必须显式配置，创建管理员后立即失效，生产日志不输出完整 token。
- TOTP 登录已明确为 TOTP-only 单因素登录；管理员敏感操作仍走二次验证升级。
- RateLimiter 默认不信任 `X-Forwarded-For`，仅可信代理 `TRUSTED_PROXY_IPS` 命中时读取。
- Docker 镜像改为 UID/GID `10001` 非 root 运行，`/app/data` 使用 named volume。
- 角色卡/世界书安全模型已改为：全站明文 `content_blobs` 去重素材库；聊天消息、房间配置、用户 encrypted blob 仍加密；`allow_relay` 只控制素材是否允许注入模型上下文。

仍需注意的残余风险：

- `passkey-only` 模式仍是安全折中：服务器可用 `SECRET_KEY` 解出并返回用户 blob key。
- access token 和 refresh token 仍依赖浏览器存储安全；生产 CSP 已禁止外部脚本和 frame/object，但 Element Plus 仍要求 `style-src 'unsafe-inline'`，XSS 与依赖治理仍需持续关注。
- 角色卡/世界书已明确不是隐私加密数据，而是明文去重素材库；UI 和文档已提示。

### code-review-graph 维护状态

2026-07-16 复查图谱状态：

- 当前图谱已更新：149 files、1166 nodes、11962 edges（2026-07-16）。
- 完整后处理已恢复：192 flows、16 communities、1166 FTS entries。
- MCP `build_or_update_graph` 先前出现 300s 超时，但 CLI 入口 `uvx code-review-graph update --repo /home/starl/ai-code/ai-group-roleplays --base HEAD --skip-postprocess` 和 `uvx code-review-graph postprocess --repo /home/starl/ai-code/ai-group-roleplays` 均可在 1 秒内完成。
- 诊断结论：不是仓库规模或后处理算法本身导致慢；更可能是 MCP server 在先前超时后残留 `serve` 子进程/线程，导致后续 MCP build/postprocess 状态异常。
- 本地 shell 没有 `code-review-graph` 命令，需使用 `uvx code-review-graph ...`，或把对应 uv tool 环境暴露到 PATH。
- 新增未跟踪文件需要先 `git add -N <path>`，否则 graph 增量更新可能无法纳入这些文件。

推荐维护命令：

```bash
uvx code-review-graph update --repo /home/starl/ai-code/ai-group-roleplays --base HEAD --skip-postprocess
uvx code-review-graph postprocess --repo /home/starl/ai-code/ai-group-roleplays
```

## 严重问题

### 1. 未鉴权的恢复重置端点

位置：`backend/app/routers/admin.py:62`

`reset_with_recovery()` 位于 `/api/admin/users/{user_id}/reset-with-recovery`，但没有 `require_admin_elevated` 依赖，也没有速率限制。任何请求者只要拿到 `user_id + recovery_key` 就能调用重置用户加密 blob。

文档将该端点标为 admin elevated，但代码没有实现该约束。

建议：

- 如果这是管理员端点，添加 `admin: dict = Depends(require_admin_elevated)`。
- 如果这是用户自助恢复端点，移出 `/api/admin`，按 username 而非 user_id 查询，并加独立速率限制和审计日志。
- 增加测试：未登录请求应返回 401/403。

### 2. 未认证 SSRF/内网探测端点

位置：`backend/app/routers/providers.py:59`

`POST /api/providers/models` 无需登录，接受任意 `base_url`，直接请求 `{base_url}/models`，并携带用户提交的 `Authorization: Bearer {api_key}`。

风险：

- 未认证内网探测。
- 服务端代发请求到攻击者控制地址。
- 没有 scheme、DNS、私网 IP、loopback、link-local 检查。

对比：`backend/app/routers/relay.py` 已有 `_check_ssrf()`，但 providers 端点没有复用。

建议：

- 至少要求登录。
- 复用并统一 SSRF 检查。
- 限制 scheme 为 `http`/`https`。
- 拒绝 private、loopback、link-local、multicast。
- 生产环境考虑 provider allowlist。

### 3. 默认或空 `SECRET_KEY` 只告警不阻断

位置：

- `backend/app/config.py:13`
- `backend/app/main.py:33`

`SECRET_KEY` 影响 JWT、refresh token、passkey-only blob key 加密。当前生产缺失或默认值时仍启动。

风险：

- JWT 可被伪造。
- refresh token 可被伪造。
- passkey-only 加密根退化。

建议：

- 增加 `ENVIRONMENT=production` 或 `APP_ENV=production`。
- 生产环境中 `SECRET_KEY in ("", "change-me-in-production")` 时直接抛错拒绝启动。
- 同样检查 `ADMIN_MASTER_KEY`。

### 4. Debug 路由生产常驻

位置：

- `backend/app/main.py:61`
- `backend/app/routers/debug.py:146`

`/api/debug` 永远注册，包含：

- 跨用户明文角色卡/世界书读取。
- WebSocket Python 执行。
- raw SQL 查询。
- 前端文件写入和 tar 热部署。

虽然要求 elevated admin，但这是生产高危管理面，一旦 admin token、XSS、反代配置或 JWT secret 出问题，会直接扩大为数据泄露或文件写入。

建议：

- 默认不注册 debug router。
- 仅在 `ENABLE_DEBUG_API=true` 时启用。
- 生产环境禁止启用，或至少加 IP allowlist、独立管理口、审计和短期令牌。

### 5. tar 上传可被 symlink/hardlink 绕过

位置：

- `backend/app/routers/debug.py:333`
- `backend/app/routers/debug.py:368`

`frontend_upload()` 只检查绝对路径和 `..`，随后调用 `tar.extractall()`。没有拒绝 symlink、hardlink、device 等 tar member 类型。

风险：

- 恶意 tar 可通过 symlink/hardlink 写出 `dist_dir`。
- 在 debug 上传权限被滥用时，可变成任意文件写入。

建议：

- 禁用 `extractall()`。
- 手动遍历 member，只允许 regular file 和 directory。
- 每个目标路径 `resolve()` 后必须仍在 `dist_dir.resolve()` 内。
- 拒绝 symlink、hardlink、device、fifo。

## 高风险问题

### 1. TOTP 是单因素登录，不是第二因素

位置：`backend/app/routers/auth.py:112`

`/api/auth/login/totp` 只需要 `username + code`，不校验密码。若产品语义是 MFA，这会降低认证强度。

建议：

- 如果目标是 MFA，改成密码登录后再 TOTP。
- 如果目标是 TOTP-only 登录，在 UI 和文档中明确，且提高限流、告警和恢复策略。

### 2. 首次管理员 setup token 写入日志

位置：`backend/app/main.py:24`

首次管理员 token 自动生成并写入日志。容器日志、云日志、运维面板泄露都会导致初始化窗口被接管。

建议：

- 生产环境必须显式注入一次性 setup token。
- 创建管理员后立即使 token 失效。
- 避免在生产日志中输出完整 token。

### 3. WebAuthn origin/rp_id 依赖请求头

位置：

- `backend/app/routers/passkey.py:81`
- `backend/app/routers/auth.py:249`

WebAuthn expected origin 和 rp_id 从 `Host`、`X-Forwarded-Host`、`X-Forwarded-Proto` 推导。如果反代未严格覆盖这些头，客户端可影响校验上下文。

建议：

- 增加固定配置：`PUBLIC_ORIGIN`、`WEBAUTHN_RP_ID`。
- 生产环境使用固定值，不从请求头推导。
- Nginx/CDN 层清洗 forwarded headers。

### 4. “所有用户数据都是密文”与实现不一致

位置：

- `backend/app/schema.sql:50`
- `backend/app/schema.sql:60`

文档宣称“服务器上所有用户数据都是密文”，但当前：

- `characters.card_text` 明文存储。
- `world_books.entries_json` 明文存储。
- debug 端点可以跨用户读取这些明文。

建议：

- 如果 E2EE 是核心承诺，应将角色卡和世界书也改为前端加密存储。
- 如果服务端需要明文用于接力，应更新文档和 UI，明确这是安全例外。

### 5. passkey-only 模式削弱端到端加密模型

位置：

- `backend/app/crypto.py:87`
- `backend/app/routers/passkey.py:346`

passkey-only 模式下，服务器用 `SECRET_KEY` 派生密钥加密并保存用户 blob key，登录后服务器可解出并返回 blob key。

这意味着服务器具备恢复用户数据密钥的能力，和“服务器不能解密用户数据”的 E2EE 语义冲突。

建议：

- 文档中明确 passkey-only 是安全折中。
- 或改用客户端侧 passkey/PRF 方案，不让服务器持有可解密 blob key 的材料。

## 中风险问题

### 1. refresh token 无服务端撤销和轮换

位置：

- `backend/app/crypto.py:29`
- `frontend/src/stores/auth.ts:6`

refresh token 存在 localStorage，服务端无 jti、无撤销表、无轮换检测。XSS 后可持续刷新 access token。

建议：

- 给 refresh token 增加 jti。
- 服务端保存 token family/版本。
- 每次刷新轮换 refresh token。
- 支持用户登出和管理员强制失效。

### 2. 速率限制信任 `X-Forwarded-For`

位置：`backend/app/rate_limiter.py:23`

如果 Nginx/CDN 没有清洗 `X-Forwarded-For`，攻击者可伪造 IP 绕过登录、注册、TOTP、recovery 限流。

建议：

- 只在可信代理后读取 forwarded header。
- 或由 Nginx 写入可信内部 header。
- 应用层配置 trusted proxy。

### 3. Docker 以 root 运行

位置：

- `Dockerfile:12`
- `backend/Dockerfile:1`

容器默认 root 运行。结合 debug 上传/文件写入面，会放大影响。

建议：

- 创建非 root 用户。
- `/app/data` 和 `/app/frontend` 精确授权。

### 4. session/localStorage 安全边界依赖无 XSS

位置：

- `frontend/src/stores/auth.ts:5`
- `frontend/src/stores/auth.ts:6`
- `frontend/src/stores/crypto.ts:49`

access token 和原始 AES key 放在 `sessionStorage`，refresh token 放在 `localStorage`。这满足“关闭清除密钥”的产品目标，但任何 XSS 都能读取 refresh token 和会话内 AES key。

建议：

- 强化 CSP。
- 禁用生产 debug 热部署。
- 避免引入 `v-html`。
- 审核依赖和动态 HTML 渲染。

## 正向观察

- 普通 rooms、messages、characters、worldbooks CRUD 多数都按 `user_id` 过滤，基础租户隔离较完整。
- `relay.py` 的自定义 `base_url` 已有 SSRF 私网地址检查。
- relay 引擎按角色构造独立 messages，符合角色上下文隔离目标。
- AI 回复通过 SSE 返回，未在后端直接落库，符合“前端加密后保存”的设计方向。
- `docker-compose.yml` 只绑定 `127.0.0.1:8000`，公网暴露主要取决于 Nginx/CDN。

## 测试缺口

已有测试覆盖：

- `backend/tests/test_crypto.py`
- `backend/tests/test_relay_engine.py`
- `backend/tests/test_ai_client.py`
- `backend/tests/test_ssh_auth.py`

缺少测试：

- 未登录访问 `/api/admin/users/{id}/reset-with-recovery` 必须失败。
- `/api/providers/models` 对私网、loopback、link-local、非 http/https 的拒绝。
- debug tar 上传拒绝 symlink/hardlink/device。
- TOTP 登录语义测试。
- 默认 `SECRET_KEY` 在生产环境 fail-fast。
- debug router 在生产环境不注册。

## 本地验证状态

尝试执行后端测试：

```bash
cd backend && python3 -m pytest tests/ -q
```

失败原因：当前环境没有安装 `pytest`。

尝试执行前端构建：

```bash
cd frontend && npm run build
```

失败原因：当前环境没有安装前端依赖，`vue-tsc` 不存在。

## 建议修复顺序

1. 修复 `reset_with_recovery` 鉴权缺失。
2. 修复 `/api/providers/models` 未认证 SSRF。
3. 生产默认禁用 `/api/debug`。
4. 修复 debug tar 安全解包。
5. 生产环境默认 secret fail-fast。
6. 澄清并修正 TOTP、passkey-only、角色卡/世界书明文存储的安全模型。
7. 补齐上述测试。
