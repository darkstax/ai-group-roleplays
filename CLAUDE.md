# ai-group-roleplays — 快捷指南

> 完整技术文档见 `AGENTS.md`;本文件为精简版,与 AGENTS.md 保持同步。

## 速览

- 多角色 AI 接力群聊:FastAPI + SQLite WAL 后端,Vue 3 前端,SSE 流式输出。
- 权威清单:`docs/*.json`(路由/表结构/前端路由/命令)。

## 常用命令

```bash
cd backend && pytest                 # 后端测试
cd frontend && npm ci && npm run build   # 前端构建
python3 tools/dev.py --install       # 开发环境初始化
```

## 关键约束

- 保持 async + SQLite WAL、SSRF 防护、Provider allow/deny;认证路径(TOTP/Passkey/令牌轮换)不可弱化。
- 加密数据保持加密;素材库按内容哈希去重,`allow_relay` 控制入上下文,不得绕过。
- 前端-only 改动走热部署(`tools/deploy-frontend`);后端/容器/nginx 改动才重建 Docker。
- Schema 变更同步 `schema.sql`、测试与 `docs/database-tables.json`。
- 部署笔记保密,不打印服务器凭据/生产密钥。

## 开发约定

- 中文提交信息(feat/fix/refactor/test/docs/chore 前缀);后端变更跑 pytest,前端跑 build。
