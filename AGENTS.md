# ai-group-roleplays — 项目技术文档

> 多角色 AI 接力群聊应用:多个 AI 角色在群聊中按规则轮流发言,SSE 流式输出;
> 附带用户/认证/管理后台,支持角色卡与规则书素材库。

## 1. 技术栈

| 类别 | 内容 |
|------|------|
| 后端 | Python 3.12 + FastAPI + uvicorn;aiosqlite(SQLite WAL);httpx(OpenAI 兼容 `/chat/completions` 流式);JWT、WebAuthn/Passkey、TOTP、`cryptography` |
| 前端 | Vue 3 + TypeScript + Vite + Element Plus + Tailwind CSS 4 + Pinia |
| 通信 | REST + SSE(无 WebSocket);SSE 事件契约见 `docs/notes/sse-events.json` |
| 部署 | Docker + nginx;`tools/deploy-frontend` 前端热部署 |
| 开发 | `python3 tools/dev.py --install`(uv 管理依赖) |

## 2. 架构概览

```
frontend(Vue 3 + Pinia)
   │  REST + SSE 流式
   ▼
backend/app(FastAPI)
   ├── routers/          # 12 个资源模块路由(认证/房间/角色/素材/管理…)
   ├── services/         # ai_client(LLM 流式)、relay_engine(接力引擎)、content_blobs(素材库)…
   ├── schema.sql        # SQLite 8 张表(权威 DDL)
   └── main.py           # create_app() 入口
        ▼
SQLite(WAL)+ 外部 LLM Provider(OpenAI 兼容,SSRF 防护 + allow/deny)
```

- **接力引擎**:每个角色独立消息视角——自己发言为 assistant,他人发言为 user 内容并标注说话者;支持角色级 model/temperature 覆盖;`@角色名` 可覆盖接力顺序;worldbook 注入保持关键词驱动且受权限控制。
- **数据模型**:用户加密数据(blob/房间配置/聊天内容)始终加密;角色卡与 worldbook 为明文内容哈希去重素材,`allow_relay` 决定是否进入模型上下文,接力生成不得绕过。
- **认证安全**:管理员路由需提升鉴权;刷新令牌轮换、TOTP、Passkey、SSH challenge-response 路径不可弱化;API key 请求级保密,禁止持久化/明文日志。

## 3. 目录结构

```
ai-group-roleplays/
├── backend/
│   ├── app/              # FastAPI 应用(main.py、routers/、services/、schema.sql)
│   └── tests/            # pytest
├── frontend/             # Vue 3 应用(views/、stores/、composables/、utils/)
├── tools/                # dev.py(安装/开发入口)、deploy-frontend(热部署)
├── docs/                 # 权威清单:directory-structure.json、api-routes.json、
│                         #   database-tables.json、frontend-routes.json、dev-commands.json、
│                         #   notes/sse-events.json、notes/frontend-state.json
├── data/                 # 运行时数据
└── AGENTS.md / CLAUDE.md # 本技术文档
```

## 4. 构建与测试

```bash
cd backend && pytest            # 后端测试
cd frontend && npm ci && npm run build   # 前端构建(另有 Playwright E2E)
python3 tools/dev.py --install  # 开发环境初始化(uv)
```

- 权威清单在 `docs/*.json`:路由、表结构、前端路由、命令清单以 JSON 为准,改动需同步。
- Schema 变更必须同步:`schema.sql`、受影响 routers/services、测试、`docs/database-tables.json`。

## 5. 运行与部署

- 入口:`backend/app/main.py` 的 `create_app()`;配置走 `.env`(pydantic-settings),生产强制校验 JWT/主密钥/init token/public origin/WebAuthn RP ID。
- **前端-only 改动走热部署**(`tools/deploy-frontend`),不重建 Docker;后端/Dockerfile/nginx/`docker-compose.yml` 改动需容器重建与部署评审。
- 部署笔记保密:不打印服务器凭据与生产密钥。

## 6. 关键约束

- **安全面**:保持 async + SQLite WAL、SSRF 防护、出站 Provider allow/deny;加密数据保持加密;认证路径不可弱化。
- **素材库**:内容哈希去重;`allow_relay` 控制入上下文,不得绕过。
- **前端状态**:认证与加密 store 持久化规则对齐 `docs/notes/frontend-state.json`;移动端用响应式状态(`isMobile`/`hasTouch`/`navMode`)切换表格/对话框模式;会话级密钥不得落入持久存储。
- **探索**:优先 code-review-graph;仓库常有广泛进行中改动,编辑前查 `git status`;清单以 `docs/*.json` 为准。

## 7. 开发约定

- 提交信息用中文,带 `feat/fix/refactor/test/docs/chore` 前缀,描述实际变更。
- 后端 API/安全/数据变更跑相关 pytest;前端变更跑 `npm run build`。
- 架构/结构变化时同步更新本文件与 `CLAUDE.md`、`docs/*.json`。
