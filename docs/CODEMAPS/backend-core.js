/**
 * backend-core — 入口、配置、数据库、依赖注入
 *
 * 涉及文件:
 *   backend/app/main.py       FastAPI 入口
 *   backend/app/config.py     pydantic-settings 配置
 *   backend/app/database.py   SQLite 连接管理 + 迁移
 *   backend/app/deps.py       认证依赖注入（get_current_user / require_admin / require_admin_elevated）
 */

// ─── main.py ──────────────────────────────────────────────────────────────
export const MAIN = {
  file: 'backend/app/main.py',
  purpose: 'FastAPI 应用入口，lifespan管理，路由挂载，SPA静态文件服务',
  keyExports: ['app: FastAPI', 'lifespan()'],
  routesMounted: [
    { prefix: '/api/setup',      router: 'setup.router',      tags: ['setup'] },
    { prefix: '/api/auth',       router: 'auth.router',       tags: ['auth'] },
    { prefix: '/api/auth',       router: 'passkey.router',    tags: ['passkey'] },
    { prefix: '/api/auth',       router: 'ssh_auth.router',   tags: ['ssh_auth'] },
    { prefix: '/api/users',      router: 'users.router',      tags: ['users'] },
    { prefix: '/api/providers',  router: 'providers.router',  tags: ['providers'] },
    { prefix: '/api/rooms',      router: 'rooms.router',      tags: ['rooms'] },
    { prefix: '/api/rooms',      router: 'relay.router',      tags: ['relay'] },
    { prefix: '/api/admin',      router: 'admin.router',      tags: ['admin'] },
    { prefix: '/api/characters', router: 'characters.router', tags: ['characters'] },
    { prefix: '/api/worldbooks', router: 'worldbooks.router', tags: ['worldbooks'] },
    { prefix: '/api/debug',      router: 'debug.router',      tags: ['debug'] },
  ],
  spaHandling: '挂载 /assets 静态目录 + catch-all 返回 index.html，支持 FRONTEND_DIST 环境变量覆盖',
  autoSetupToken: '首次启动自动生成 first_admin_token（secrets.token_urlsafe(32)），输出到控制台',
};

// ─── config.py ────────────────────────────────────────────────────────────
export const CONFIG = {
  file: 'backend/app/config.py',
  purpose: '环境变量配置（pydantic-settings），.env 文件加载',
  fields: [
    { name: 'app_name',             default: '"AI Group Roleplays"' },
    { name: 'database_url',         default: '"sqlite+aiosqlite:///./data/chat.db"' },
    { name: 'database_path',        default: '"data/chat.db"' },
    { name: 'secret_key',           default: '"change-me-in-production"', warning: '生产环境必须更换' },
    { name: 'jwt_algorithm',        default: '"HS256"' },
    { name: 'jwt_expire_minutes',   default: '120' },
    { name: 'admin_master_key',     default: '""',              note: '加密恢复密钥用，服务器迁移需携带' },
    { name: 'providers_config',     default: '"config/providers.json"' },
    { name: 'first_admin_token',    default: '""',              note: '首次启动自动生成' },
  ],
};

// ─── database.py ──────────────────────────────────────────────────────────
export const DATABASE = {
  file: 'backend/app/database.py',
  purpose: 'SQLite 异步连接管理 + 增量列迁移',
  keyFunctions: [
    { name: 'get_db()',            desc: '单例连接池，WAL + FK 模式，row_factory=Row' },
    { name: 'get_db_connection()', desc: '新建独立连接（WebSocket 等非 Depends 场景）' },
    { name: 'init_db()',           desc: '启动时执行 schema.sql + _migrate_columns()' },
    { name: '_migrate_columns()',  desc: 'ALTER TABLE ADD COLUMN 增量迁移，静默忽略重复列' },
    { name: 'close_db()',          desc: '关闭连接（lifespan shutdown）' },
  ],
  migrations: [
    'characters.model TEXT',
    'characters.temperature REAL',
    'characters.avatar_url TEXT',
    'users.passkey_only_enabled INTEGER',
    'users.passkey_encrypted_blob_key TEXT',
    'users.ssh_public_keys TEXT',
  ],
};

// ─── deps.py ──────────────────────────────────────────────────────────────
export const DEPS = {
  file: 'backend/app/deps.py',
  purpose: 'FastAPI 依赖注入 — Bearer Token 认证 + 权限守卫',
  dependencies: [
    { name: 'bearer_scheme',     type: 'HTTPBearer',  desc: 'Authorization header 解析' },
    { name: 'get_current_user',  type: 'Depends',      desc: '验证 JWT → 返回 user dict（含 auth_level/ auth_method）' },
    { name: 'require_admin',     type: 'Depends',      desc: '检查 role==admin' },
    { name: 'require_admin_elevated', type: 'Depends', desc: '检查 role==admin AND auth_level==elevated' },
  ],
  note: 'user dict 来自 SQLite rows + JWT payload 合并，包含所有 users 表字段',
};
