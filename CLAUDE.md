# CLAUDE.md — AI Group Roleplays

## 项目概述

多 AI 群聊角色扮演平台。用户导入角色卡和世界书后，多个 AI 角色在群聊界面中按接力顺序发言，各自维护独立上下文，不串戏。

**定位**：比 SillyTavern 简单，比 Character.AI 开放 — 自备 API Key、自备角色卡的轻量群聊工具。

**部署地址**：`chat.stxload.icu`（腾讯云 Lighthouse 2C/2G → EdgeOne CDN → Nginx 反代 → Docker）

## 代码地图 (Codemaps)

项目代码地图位于 `docs/CODEMAPS/`，每个模块一个 JS 文件，**优先使用代码地图而非全局搜索**：

| 模块 | 文件 | 覆盖内容 |
|------|------|---------|
| 索引 | `docs/CODEMAPS/index.js` | 项目架构概览、模块导航、数据流总图 |
| 后端核心 | `docs/CODEMAPS/backend-core.js` | main.py / config / database / deps |
| 后端加密 | `docs/CODEMAPS/backend-crypto.js` | crypto.py / ssh_verify.py |
| 后端模型 | `docs/CODEMAPS/backend-models.js` | Pydantic 模型 / schema.sql DDL |
| 认证路由 | `docs/CODEMAPS/backend-routers-auth.js` | auth / passkey / ssh_auth / setup |
| 数据路由 | `docs/CODEMAPS/backend-routers-data.js` | rooms / relay / characters / worldbooks / users |
| 管理路由 | `docs/CODEMAPS/backend-routers-admin.js` | admin / providers / debug |
| 业务服务 | `docs/CODEMAPS/backend-services.js` | relay_engine / ai_client / worldbook_matcher |
| 后端测试 | `docs/CODEMAPS/backend-tests.js` | conftest + 4 个测试文件 |
| 前端核心 | `docs/CODEMAPS/frontend-core.js` | main.ts / App.vue / router / style / vite / package |
| 前端状态 | `docs/CODEMAPS/frontend-stores.js` | Pinia stores + composables |
| 前端组件 | `docs/CODEMAPS/frontend-components.js` | 通用组件 + utils |
| 前端页面 | `docs/CODEMAPS/frontend-views.js` | 全部 14 个页面组件 |
| 基础设施 | `docs/CODEMAPS/infrastructure.js` | Docker / Nginx / 部署 / 工具脚本 |

**使用方式**：修改代码时先读对应模块的 CODEMAP 文件，获取函数签名、路由端点、数据流等结构化信息，避免全文搜索。

## 强制规则

### 1. 所有开发必须通过 superpowers 技能执行

本项目的任何开发任务（新功能、bug 修复、重构、代码审查等），**必须**先调用对应的 superpowers 技能（如 `brainstorming`、`writing-plans`、`test-driven-development`、`systematic-debugging` 等），不得跳过技能直接动手写代码。

流程：收到任务 → 判断适用的 superpowers 技能 → 调用 Skill 工具 → 按技能指引执行。

### 2. 上下文窗口超过 65% 时自动保存记忆并压缩

当会话的上下文窗口使用量超过 65% 时，**必须**自动执行以下序列：
1. 先执行 `/remember`（agentmemory:remember）— 将当前会话中的关键决策、进展、遗留问题保存到长期记忆
2. 再执行 `/compact` — 压缩上下文窗口，释放空间

不得等到上下文接近耗尽才处理；一旦检测到超过 65% 阈值就立即执行。

### 3. 修改前端文件后优先走 SSH 热更新，而非重建 Docker

修改 `frontend/src/` 下任何文件后，**优先使用热更新通道**，避免重建整个 Docker 镜像：

```bash
# Step 1: 本地构建
cd frontend && npm run build

# Step 2: 通过 SSH 密钥推送到服务器
cd .. && python tools/frontend_deploy.py deploy --dist ./frontend/dist

# Step 3: 验证
curl -s "http://localhost:8000/" | grep '.css'  # 确认 index.html 引用的是新 CSS 文件名
```

**仅在以下情况才需要 Docker 重建：**
- 修改了 `backend/` 下的 Python 文件
- 修改了 `Dockerfile` 或 `nginx/` 配置
- 修改了 `docker-compose.yml`
- 热更新后出现问题需要回滚时

**仅修改前端时重建 Docker 是浪费** — npm build 在本地只需 1 秒，Docker 重建需要 2 分钟以上。

### 4. 移动端适配规则

- 新增 `useResponsive` composable 提供 `isMobile` / `hasTouch` / `navMode` 三模式检测
- 新增 `MobileTabBar`（触摸设备底部导航）+ `MobileDrawer`（桌面窄屏汉堡菜单）
- `AppLayout` 根据 `navMode` 自动切换 sidebar / tabbar / drawer
- 表格页面使用 `v-if="isMobile"` 切换卡片列表
- 手机端 `<768px` 时 Dialog 自动全屏（全局 CSS `@media` 控制）
- 聊天页手机端 header 简化为 ← 返回 + 房间名 + `…` 更多菜单

## 技术栈

| 层 | 选型 |
|---|------|
| 后端 | Python 3.12 + FastAPI + aiosqlite |
| 数据库 | SQLite（WAL 模式），数据文件 `data/chat.db` |
| 前端 | Vue 3 + TypeScript + Vite 8 + Element Plus + Tailwind CSS 4 + Pinia |
| AI 调用 | httpx + OpenAI 兼容接口（流式 SSE） |
| 认证 | bcrypt + JWT (PyJWT) + WebAuthn (passkey) + TOTP (pyotp) |
| 加密 | 前端 Web Crypto API (PBKDF2 + AES-256-GCM) + 后端 cryptography |
| 部署 | Docker Compose + Nginx + EdgeOne CDN |

## 目录结构

```
AI_Group_Roleplays/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口，挂载路由和 SPA 静态文件
│   │   ├── config.py            # pydantic-settings 配置
│   │   ├── database.py          # SQLite 连接管理 + 迁移
│   │   ├── schema.sql           # 建表 DDL（database.py 在启动时 executescript）
│   │   ├── models.py            # Pydantic 请求/响应模型
│   │   ├── crypto.py            # 服务端加密（bcrypt, JWT, TOTP, AES-GCM, 恢复密钥）
│   │   ├── deps.py              # FastAPI 依赖注入（认证中间件）
│   │   ├── routers/             # API 路由
│   │   │   ├── auth.py          # 注册/登录/TOTP/Passkey/管理员升级
│   │   │   ├── users.py         # 用户 blob CRUD、改密码
│   │   │   ├── rooms.py         # 房间 + 消息 CRUD
│   │   │   ├── relay.py         # 接力引擎端点（SSE 流式）
│   │   │   ├── providers.py     # 默认提供商列表（只读）
│   │   │   ├── characters.py    # 角色卡 CRUD
│   │   │   ├── worldbooks.py    # 世界书 CRUD
│   │   │   ├── admin.py         # 邀请码、用户管理、恢复密钥
│   │   │   ├── setup.py         # 首次管理员初始化
│   │   │   └── passkey.py       # WebAuthn 注册/认证
│   │   └── services/
│   │       ├── relay_engine.py  # 核心接力逻辑（构建上下文、调用 AI、流式输出）
│   │       ├── ai_client.py     # OpenAI 兼容 API 调用（流式 + 同步）
│   │       └── worldbook_matcher.py  # 世界书关键词匹配
│   ├── config/
│   │   └── providers.json       # 默认 AI 提供商配置
│   ├── tests/                   # pytest 测试
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── views/               # 页面组件
│   │   ├── components/          # 通用组件（AppLayout, ChatBubble）
│   │   ├── stores/              # Pinia（auth.ts, crypto.ts）
│   │   ├── composables/         # 组合式函数（useApi, useTheme, useSidebar）
│   │   ├── utils/               # 工具（auth.ts, webauthn.ts）
│   │   ├── router/index.ts      # Vue Router
│   │   ├── main.ts              # 入口
│   │   ├── App.vue              # 根组件（安全上下文检查）
│   │   └── style.css            # 全局样式 + CSS 变量主题
│   ├── package.json
│   ├── vite.config.ts
│   └── index.html
├── nginx/
│   └── chat.stxload.icu.conf    # Nginx 反代配置（含 SSE 支持）
├── data/                        # SQLite 数据（gitignore）
├── docs/superpowers/            # 设计文档和实施计划
├── docker-compose.yml
├── Dockerfile                   # 多阶段构建（前端 build → 后端 + 静态文件）
├── build.sh                     # 一键构建脚本
├── .env                         # SECRET_KEY + ADMIN_MASTER_KEY
└── .gitignore
```

## 核心架构

### 端到端加密模型

这是本项目最关键的设计决策。**服务器上所有用户数据都是密文**。

```
注册/登录：
  密码 → PBKDF2(100k iterations) → AES-256 密钥 K
  K 加密 {API Keys, 角色卡, 世界书, 房间配置, 聊天内容} → 密文存储

Session 管理：
  K → sessionStorage（关闭标签页自动清除）
  密文 → localStorage（刷新页面保留）
  页面刷新 → 从 sessionStorage 恢复 K + 从 localStorage 读密文 → 直接解密

API Key 传输：
  前端将 API Key 放在 X-Api-Key Header → 服务器用完即弃，不存储
```

**后果**：
- 服务端无法搜索聊天内容（密文）
- 服务端不知道用户的角色卡/世界书内容
- 接力引擎需要前端在请求体中发送解密后的配置和历史

### 接力引擎（核心逻辑）

`backend/app/services/relay_engine.py` — 多 AI 角色按顺序发言的引擎。

**消息上下文隔离**：
- 每个 AI 角色看到的 messages 数组独立构建
- 自己的历史作为 `assistant`，其他角色的话作为 `user` + 名字标签 `【角色名】：内容`
- 不同角色可以绑定不同的模型和温度

**接力流程**（auto_relay = true）：
```
用户发消息 → 存储密文 → 按 relay_order 依次调用每个角色的 AI
  → 每个角色的回复通过 SSE 流式推送给前端
  → 出错则中断本轮
```

**@mention 机制**：用户消息中 `@角色名` 可以指定只让该角色回复（跳过接力顺序）。

**世界书注入**：`worldbook_matcher.py` 做关键词子串匹配，将命中的世界书条目注入 AI 上下文。

### 认证体系

- **普通用户**：邀请码注册 + 密码登录
- **管理员**：三要素认证（密码 / TOTP / Passkey），普通操作三选一，管理员操作需要二次验证
- **管理员升级**：`auth_level` 从 `normal` 升级到 `elevated`，JWT 中记录
- **恢复密钥**：管理员主密钥加密存储，用户忘记密码时可恢复

## 开发命令

### 后端

```bash
# 安装依赖
cd backend && pip install -r requirements.txt

# 启动开发服务器
cd backend && uvicorn app.main:app --reload --port 8000

# 运行测试
cd backend && python -m pytest tests/ -v

# 运行单个测试文件
cd backend && python -m pytest tests/test_crypto.py -v
```

### 前端

```bash
# 安装依赖
cd frontend && npm install

# 开发服务器（自动代理 /api → localhost:8000）
cd frontend && npm run dev

# 类型检查 + 构建
cd frontend && npm run build

# 预览构建产物
cd frontend && npm run preview
```

### 前端热部署（SSH 密钥）

```bash
# 本地构建后推送到服务器（无需 Docker 重建）
cd frontend && npm run build
cd .. && python tools/frontend_deploy.py deploy --dist ./frontend/dist

# 单文件热修复
python tools/frontend_deploy.py put assets/index-abc123.css

# 查看远端前端状态
python tools/frontend_deploy.py status

# 环境变量
# SSH_KEY_PATH  — SSH 私钥路径（默认 ~/.ssh/id_ed25519）
# SSH_SERVER    — 服务器地址（默认 https://chat.stxload.icu）
# SSH_KEY_PASSWORD — 私钥密码（加密私钥时使用）
```

### Docker（仅后端或全栈修改时）

```bash
# 后端修改 → 普通构建即可（前端层走缓存）
docker compose build && docker compose up -d

# 全栈大改 → 无缓存构建
docker compose build --no-cache && docker compose up -d

# 查看日志
docker logs ai-group-chat

# 一键构建（仅首次或重大变更）
bash build.sh
```

## API 路由总览

| 前缀 | 路由文件 | 功能 |
|------|---------|------|
| `/api/setup` | setup.py | `GET /status`（检查管理员是否已创建），`POST /init`（首次创建管理员） |
| `/api/auth` | auth.py | `POST /register`, `/login`, `/login/totp`, `/totp/setup`, `/admin/upgrade` |
| `/api/auth` | passkey.py | `POST /passkey/register/options`, `/passkey/register/verify`, `/passkey/login/options`, `/passkey/login/verify`, `/passkey-only/enable`, `/passkey-only/disable` |
| `/api/users` | users.py | `GET/PUT /me/blob`, `POST /me/change-password`, `GET /me` |
| `/api/rooms` | rooms.py | CRUD `/`, `/{id}`, `/{id}/messages` |
| `/api/rooms` | relay.py | `POST /{id}/relay`（SSE），`DELETE /{id}/messages/{msg_id}`（删除及之后所有消息） |
| `/api/providers` | providers.py | `GET /`（只读，返回 providers.json） |
| `/api/characters` | characters.py | CRUD `/`, `/{id}` |
| `/api/worldbooks` | worldbooks.py | CRUD `/`, `/{id}`, `POST /import` |
| `/api/admin` | admin.py | `POST /invites`, `GET /invites`, `GET /users`, `POST /users/{id}/recovery-key`, `POST /users/{id}/reset-with-recovery` |
| `/api/auth` | ssh_auth.py | `POST /ssh/register`, `GET /ssh/keys`, `DELETE /ssh/keys/{fp}`, `POST /ssh/challenge`, `POST /ssh/verify` |
| `/api/auth` | auth.py | `POST /recovery`（自助恢复密钥重置） |
| `/api/debug` | debug.py | `GET /data/{type}`（明文数据），`WS /terminal`（交互终端） |

## 数据库表

| 表 | 关键字段 | 说明 |
|---|---------|------|
| `users` | encrypted_blob, salt, iv, totp_*, passkey_* | 用户数据全加密，认证多要素 |
| `invite_codes` | code, is_used, expires_at | 一次性邀请码 |
| `rooms` | user_id, name, encrypted_config, config_iv | 房间名明文（列表展示），配置密文 |
| `messages` | room_id, role, speaker, content, iv | 内容密文，speaker 明文 |
| `characters` | user_id, name, card_text, model, temperature, avatar_url | 角色卡（服务端存储，明文） |
| `world_books` | user_id, name, description, entries_json | 世界书（JSON 存储） |

**迁移**：`database.py` 中的 `_migrate_columns()` 用 `ALTER TABLE ADD COLUMN` 做增量迁移，新列带默认值。

## 前端路由

| 路由 | 页面 | 权限 |
|------|------|------|
| `/login` | 登录（密码/TOTP/Passkey 三选一） | 公开 |
| `/register` | 注册（需邀请码） | 公开 |
| `/setup` | 首次管理员设置 | 公开（一次性 token） |
| `/` | 仪表盘 | 登录后 |
| `/rooms` | 房间列表 | 登录后 |
| `/rooms/:id` | 聊天界面 | 登录后 |
| `/rooms/:id/settings` | 房间设置 | 登录后 |
| `/library/characters` | 角色卡库 | 登录后 |
| `/library/worldbooks` | 世界书库 | 登录后 |
| `/providers` | API 提供商配置 | 登录后 |
| `/settings/account` | 个人设置 | 登录后 |
| `/admin/invites` | 邀请码管理 | 管理员（已升级） |
| `/admin/users` | 用户管理 | 管理员（已升级） |

## SSH 密钥调试工具

`tools/ssh_debug.py` — 使用本地 SSH 私钥进行 challenge-response 认证，获取 elevated admin JWT，调用调试 API。

**依赖**：Python 3.12 + `cryptography`（`pip install cryptography`）

**用法**：
```powershell
# 获取 elevated JWT
"C:\Program Files\Python312\python.exe" tools/ssh_debug.py

# 调用调试 API（快捷别名）
python tools/ssh_debug.py state                    # 系统状态
python tools/ssh_debug.py users                    # 用户列表
python tools/ssh_debug.py characters               # 角色卡列表
python tools/ssh_debug.py rooms                    # 房间列表
python tools/ssh_debug.py rooms/1/messages         # 房间消息

# 调用任意调试 API（完整路径）
python tools/ssh_debug.py /api/debug/data/state

# WebSocket 交互终端
python tools/ssh_debug.py --terminal               # 需要 websocket-client

# 使用已有 JWT
python tools/ssh_debug.py --token "eyJ..." state
```

**环境变量**：
| 变量 | 默认值 | 说明 |
|------|--------|------|
| `SSH_KEY_PATH` | `~/.ssh/id_ed25519` | SSH 私钥路径 |
| `SSH_SERVER` | `https://chat.stxload.icu` | 服务器地址 |

**认证流程**：客户端用私钥签名服务端 nonce → 服务端验证公钥 → 自动发放 elevated admin JWT（无需密码/2FA）。

**调试终端内置命令**：`/sql <query>`, `/state`, `/users`, `/rooms [user_id]`, `/help`

## 开发注意事项

### 安全相关

- **Web Crypto API 限制**：前端加密需要 HTTPS 或 localhost，App.vue 会在不安全上下文时显示阻断页
- **JWT secret**：`.env` 中的 `SECRET_KEY` 必须在生产环境更换
- **SSRF 防护**：`relay.py` 中自定义 `base_url` 只允许 http/https scheme
- **Passkey challenge**：存储在内存中（单进程，重启丢失，对本应用可接受）
- **管理员主密钥**：`ADMIN_MASTER_KEY` 用于加密恢复密钥，服务器迁移时需手动带过去

### 前端状态管理

- **auth store**：JWT + role 存 sessionStorage
- **crypto store**：派生密钥存 sessionStorage，加密 blob 存 localStorage
- **路由守卫**：检查 token + derived_key 完整性，缺失则跳转登录页
- **主题系统**：CSS 变量 + `useTheme` composable，支持亮/暗模式
- **侧边栏**：`useSidebar` composable，可折叠

### 接力引擎细节

- `relay_engine.py` 的 `build_character_messages()` 负责为每个角色构建独立的 messages 数组
- 角色卡从数据库读取（`characters` 表），世界书也从数据库读取（`world_books` 表）
- 每个角色可覆盖房间级别的 model 和 temperature
- 思维模式（thinking mode）通过 `thinking` + `thinking_budget` 参数控制，thinking 模式下不支持自定义 temperature

### SSE 流式事件

```
event: token      → {"speaker": "角色名", "delta": "增量文本"}
event: turn_done  → {"speaker": "角色名"}
event: round_done → {"new_messages_count": N}
event: error      → {"speaker": "角色名", "error": "错误信息"}
```

### 构建和部署

- **Dockerfile**：多阶段构建 — Stage 1 用 node:20-slim 构建前端，Stage 2 用 python:3.12-slim 运行后端并托管前端静态文件
- **Nginx**：必须配置 SSE 支持（`proxy_buffering off`）
- **SPA fallback**：FastAPI 的 `/{full_path:path}` catch-all 路由返回 `index.html`
- **前端 dist 覆盖**：可通过 `FRONTEND_DIST` 环境变量指定自定义前端路径

### 测试

- 测试用 `conftest.py` 创建临时 SQLite 数据库，通过 dependency override 注入
- `test_crypto.py`：加密/解密/JWT 测试
- `test_relay_engine.py`：接力引擎的消息构建逻辑测试
- `test_ai_client.py`：AI 请求体构建测试
