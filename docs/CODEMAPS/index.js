/**
 * AI Group Roleplays — Code Map Index
 *
 * 项目架构概览与文件索引。每个模块详情见对应的 .js 文件。
 *
 * Generated: 2026-05-30
 * Framework: FastAPI (Python 3.12) + Vue 3 (TypeScript) + SQLite (WAL)
 * Deployment: Docker Compose + Nginx + EdgeOne CDN @ chat.stxload.icu
 */

export const PROJECT = {
  name: 'AI Group Roleplays',
  stack: {
    backend:  { lang: 'Python 3.12', framework: 'FastAPI',   db: 'SQLite (WAL)',      async: 'aiosqlite + httpx' },
    frontend: { lang: 'TypeScript',   framework: 'Vue 3 + Vite 8', ui: 'Element Plus + Tailwind CSS 4', state: 'Pinia' },
    crypto:   'Web Crypto API (PBKDF2 + AES-256-GCM) + bcrypt + PyJWT',
    auth:     'JWT (HS256) + WebAuthn/Passkey + TOTP + SSH challenge-response + 恢复密钥',
    deploy:   'Docker Compose (multi-stage) + Nginx reverse proxy + EdgeOne CDN',
  },
  server: {
    ip: '106.52.167.137',
    domain: 'chat.stxload.icu',
    os: 'OpenCloudOS 8',
    specs: '2C/2G/40GB SSD',
  },
};

export const MODULES = {
  'backend-core':          { file: 'backend-core.js',          desc: '入口、配置、数据库、依赖注入' },
  'backend-crypto':        { file: 'backend-crypto.js',        desc: '加密解密、JWT、TOTP、SSH验证' },
  'backend-models':        { file: 'backend-models.js',        desc: 'Pydantic 请求/响应模型、数据库 DDL' },
  'backend-routers-auth':  { file: 'backend-routers-auth.js',  desc: '认证路由（注册/登录/TOTP/Passkey/SSH/Setup）' },
  'backend-routers-data':  { file: 'backend-routers-data.js',  desc: '业务路由（房间/接力/角色/世界书/用户）' },
  'backend-routers-admin': { file: 'backend-routers-admin.js', desc: '管理路由（邀请码/提供商/调试）' },
  'backend-services':      { file: 'backend-services.js',      desc: '核心服务（接力引擎/AI客户端/世界书匹配）' },
  'backend-tests':         { file: 'backend-tests.js',         desc: '后端测试' },
  'frontend-core':         { file: 'frontend-core.js',         desc: '前端入口、路由、构建配置' },
  'frontend-stores':       { file: 'frontend-stores.js',       desc: 'Pinia 状态管理（认证/加密）' },
  'frontend-composables':  { file: 'frontend-composables.js',  desc: '组合式函数（API/响应式/侧边栏/主题）' },
  'frontend-utils':        { file: 'frontend-utils.js',        desc: '浏览器端工具（认证挂钩/WebAuthn）' },
  'frontend-components':   { file: 'frontend-components.js',   desc: '通用组件' },
  'frontend-views':        { file: 'frontend-views.js',        desc: '页面组件' },
  'infrastructure':        { file: 'infrastructure.js',        desc: '部署、Nginx、工具脚本' },
};

export const DATA_FLOW = {
  '用户操作': '浏览器 Web Crypto 加密 → HTTPS → Nginx → FastAPI → SQLite',
  'passkey':  '浏览器 Credential API → 后端 webauthn 库 → 验证签名 → JWT',
  '接力引擎': '前端SSE监听 → POST /relay → relay_engine.py → httpx流式 → SSE token事件',
  '加密存储': '密码→PBKDF2→AES密钥→加密blob→localStorage(密文)+sessionStorage(密钥)',
};
