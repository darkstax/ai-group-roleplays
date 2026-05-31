# CLAUDE.md — AI Group Roleplays

## 项目概述

多 AI 群聊角色扮演平台。用户导入角色卡和世界书后，多个 AI 角色在群聊界面中按接力顺序发言，各自维护独立上下文，不串戏。

**定位**：比 SillyTavern 简单，比 Character.AI 开放 — 自备 API Key、自备角色卡的轻量群聊工具。

**部署地址**：`chat.stxload.icu`（腾讯云 Lighthouse 2C/2G → EdgeOne CDN → Nginx 反代 → Docker）

## 知识图谱（code-review-graph）

**本项目已配备代码知识图谱，探索代码时优先使用 MCP 工具，不要手动 Grep/Glob/Read。**

| 需求 | 使用 |
|------|------|
| 理解整体架构 | `get_architecture_overview` |
| 查找函数/类 | `semantic_search_nodes` |
| 追踪调用关系 | `query_graph` (callers_of / callees_of / imports_of) |
| 代码审查 | `detect_changes` + `get_review_context` |
| 影响分析 | `get_impact_radius` + `get_affected_flows` |
| 执行路径 | `list_flows` + `get_flow` |
| 社区/模块 | `list_communities` + `get_community` |

图谱覆盖：90 文件 / 547 节点 / 4562 边 / 75 执行流 / 12 社区，含前后端全部模块（含 `tools/deploy-frontend/`）。

修改代码后图谱自动增量更新。仅在图谱未覆盖时才回退到 Grep/Glob/Read。

## 文档索引

| 类别 | 路径 | 内容 |
|------|------|------|
| 目录结构 | `docs/directory-structure.json` | 完整项目文件树 |
| API 路由 | `docs/api-routes.json` | 全部 API 端点（方法/路径/说明/权限） |
| 数据库表 | `docs/database-tables.json` | 6 张表的字段和备注 + 迁移说明 |
| 前端路由 | `docs/frontend-routes.json` | 13 条路由 + 路由守卫逻辑 |
| 开发命令 | `docs/dev-commands.json` | 后端/前端/热部署/Docker 完整命令 |
| 安全相关 | `docs/notes/security.json` | Crypto上下文、JWT、SSRF、Passkey、ADMIN_MASTER_KEY |
| 状态管理 | `docs/notes/frontend-state.json` | auth/crypto store 持久化策略、路由守卫、主题 |
| 接力引擎 | `docs/notes/relay-engine.json` | 消息构建、角色覆盖、世界书注入、@mention |
| SSE 事件 | `docs/notes/sse-events.json` | token/turn_done/round_done/error 格式与前后端处理 |
| 构建部署 | `docs/notes/build-deploy.json` | Docker/Nginx/部署流程/服务器信息 |
| 测试 | `docs/notes/testing.json` | conftest 机制、覆盖范围、已知问题 |
| SSH 工具 | `docs/notes/ssh-debug-tool.json` | SSH 调试工具全部命令 + 环境变量 |

## 强制规则

### 1. 所有开发必须通过 superpowers 技能执行

本项目的任何开发任务，**必须**先调用对应的 superpowers 技能（`brainstorming`、`writing-plans`、`test-driven-development`、`systematic-debugging` 等），不得跳过技能直接动手写代码。

### 2. 上下文窗口超过 65% 时自动保存记忆并压缩

检测到超过 65% 阈值 → 先 `/remember` → 再 `/compact`。

### 3. 修改前端文件后优先走 CLI 热部署，而非重建 Docker

```bash
cd frontend && npm run build
cd ../tools/deploy-frontend && npm run dev -- full --skip-build
```

或 Python 备选：`python tools/frontend_deploy.py deploy --dist ./frontend/dist`

Fallback SCP：`scp -r frontend/dist/* root@106.52.167.137:/dockerData/ai-group-chat/frontend-dist/`

**仅修改 `backend/`、`Dockerfile`、`nginx/`、`docker-compose.yml` 时才需要 Docker 重建。**

### 4. 移动端适配规则

- `useResponsive` → `isMobile` / `hasTouch` / `navMode` 三模式
- `AppLayout` 按 `navMode` 自动切换 sidebar / tabbar / drawer
- 表格 `v-if="isMobile"` 切换卡片列表；手机 `<768px` Dialog 自动全屏

## 技术栈

| 层 | 选型 |
|---|------|
| 后端 | Python 3.12 + FastAPI + aiosqlite |
| 数据库 | SQLite（WAL），`data/chat.db` |
| 前端 | Vue 3 + TypeScript + Vite 8 + Element Plus + Tailwind CSS 4 + Pinia |
| AI 调用 | httpx + OpenAI 兼容接口（流式 SSE） |
| 认证 | bcrypt + JWT (HS256) + WebAuthn/Passkey + TOTP + SSH challenge-response |
| 加密 | 前端 Web Crypto API (PBKDF2+AES-256-GCM) + 后端 cryptography |
| 部署 | Docker Compose (multi-stage) + Nginx + EdgeOne CDN |

## 核心架构

### 端到端加密模型

**服务器上所有用户数据都是密文**。

```
密码 → PBKDF2(100k) → AES-256 K → 加密 {API Keys, 角色卡, 世界书, 房间配置, 聊天}
K → sessionStorage（关闭清除）/ 密文 → localStorage（刷新保留）
API Key → X-Api-Key Header → 服务器用完即弃
```

### 接力引擎

`backend/app/services/relay_engine.py` — 多 AI 角色按序发言。

- 每个角色的 messages 独立构建（自己的 → assistant，他人 → user + `【角色名】`）
- 角色可覆盖 model 和 temperature，支持 thinking 模式
- `@角色名` 跳过接力顺序；世界书关键词子串匹配注入

### 认证体系

普通用户：邀请码 + 密码/Passkey/TOTP。管理员：三要素 + 二次验证 → `auth_level: elevated` JWT。恢复密钥由 ADMIN_MASTER_KEY 加密存储。
