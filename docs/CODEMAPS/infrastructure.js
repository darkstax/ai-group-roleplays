/**
 * infrastructure — 部署、Nginx、工具脚本、Docker
 *
 * 涉及文件:
 *   docker-compose.yml         Docker Compose 编排
 *   Dockerfile                 多阶段构建
 *   build.sh                   一键构建脚本
 *   nginx/chat.stxload.icu.conf Nginx 反代配置
 *   tools/frontend_deploy.py   前端热更新部署脚本
 *   tools/ssh_debug.py         SSH 密钥调试工具
 */

// ─── docker-compose.yml ───────────────────────────────────────────────────
export const DOCKER_COMPOSE = {
  file: 'docker-compose.yml',
  service: {
    name: 'ai-group-chat',
    build: '. (Dockerfile)',
    restart: 'unless-stopped',
    ports: '127.0.0.1:8000:8000',
    volumes: ['./data:/app/data'],
    env: ['SECRET_KEY', 'ADMIN_MASTER_KEY'],
  },
};

// ─── Dockerfile ────────────────────────────────────────────────────────────
export const DOCKERFILE = {
  file: 'Dockerfile',
  stages: {
    frontendBuild: { from: 'node:20-slim', steps: ['npm ci', 'npm run build'], output: '/build/dist' },
    backend: { from: 'python:3.12-slim', steps: ['pip install', 'COPY backend/', 'COPY --from=frontend-build /build/dist /app/frontend/dist', 'mkdir data'], cmd: 'uvicorn app.main:app --host 0.0.0.0 --port 8000' },
  },
};

// ─── build.sh ─────────────────────────────────────────────────────────────
export const BUILD_SH = {
  file: 'build.sh',
  purpose: '一键构建脚本（前端 build + Docker compose build）',
  steps: ['cd frontend && npm run build', 'cd .. && docker compose build'],
};

// ─── nginx/chat.stxload.icu.conf ──────────────────────────────────────────
export const NGINX_CONF = {
  file: 'nginx/chat.stxload.icu.conf',
  note: '这是本地参考文件。服务器实际配置在 /etc/nginx/conf.d/manager.conf 的最后一个 server block',
  serverName: 'chat.stxload.icu',
  listen: '80（HTTP，EdgeOne 在前面终止 TLS）',
  proxyPass: 'http://127.0.0.1:6541 (Docker 端口映射 8000→6541)',
  keySettings: [
    'client_max_body_size 50m — 世界书上传',
    'proxy_buffering off; proxy_cache off; chunked_transfer_encoding off — SSE 支持',
    'proxy_set_header Host/X-Real-IP/X-Forwarded-For/X-Forwarded-Proto',
    'proxy_http_version 1.1; Upgrade + Connection headers',
    'sub_filter 注入 ICP 备案信息',
  ],
};

// ─── tools/frontend_deploy.py ─────────────────────────────────────────────
export const FRONTEND_DEPLOY = {
  file: 'tools/frontend_deploy.py',
  purpose: '前端热更新（SSH 密钥 → 服务器 → 替换 dist 文件）',
  commands: [
    'deploy --dist ./frontend/dist  — 全量部署',
    'put <file>                     — 单文件热修复',
    'status                         — 查看远端状态',
  ],
  auth: 'SSH 私钥（~/.ssh/id_ed25519）',
  server: 'https://chat.stxload.icu',
};

// ─── tools/ssh_debug.py ───────────────────────────────────────────────────
export const SSH_DEBUG = {
  file: 'tools/ssh_debug.py',
  purpose: 'SSH 密钥 challenge-response 调试工具 — 获取 elevated admin JWT 调用调试 API',
  usage: [
    'python tools/ssh_debug.py                  — 获取 elevated JWT',
    'python tools/ssh_debug.py state            — 系统状态',
    'python tools/ssh_debug.py users            — 用户列表',
    'python tools/ssh_debug.py characters       — 角色卡列表',
    'python tools/ssh_debug.py /api/debug/data/...  — 任意调试 API',
    'python tools/ssh_debug.py --terminal       — WebSocket 交互终端',
    'python tools/ssh_debug.py --token "..." state — 使用已有 JWT',
  ],
  env: {
    SSH_KEY_PATH: '~/.ssh/id_ed25519',
    SSH_SERVER: 'https://chat.stxload.icu',
  },
};

// ─── 服务器拓扑 ───────────────────────────────────────────────────────────
export const SERVER_TOPOLOGY = {
  public: 'EdgeOne CDN (chat.stxload.icu → CNAME → 106.52.167.137)',
  nginx: '宿主机 Nginx (:80) → proxy_pass http://127.0.0.1:6541',
  docker: 'ai-group-chat container (6541→8000) — uvicorn on :8000',
  data: '宿主机 /dockerData/ai-group-chat/data/ → 容器 /app/data/ (volume bind)',
  ssl: 'EdgeOne 免费 TrustAsia 证书，HTTP→HTTPS 301',
  icp: '闽ICP备2026007782号 + 闽公网安备35010402351849号',
};
