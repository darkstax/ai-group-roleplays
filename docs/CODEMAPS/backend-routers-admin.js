/**
 * backend-routers-admin — 管理/提供商/调试路由
 *
 * 涉及文件:
 *   backend/app/routers/admin.py      邀请码管理、用户管理、恢复密钥
 *   backend/app/routers/providers.py  AI 提供商配置 + 模型获取 + 缓存
 *   backend/app/routers/debug.py     调试 API（REST 明文数据 + WebSocket 终端）
 */

// ─── admin.py ─────────────────────────────────────────────────────────────
export const ADMIN_ROUTER = {
  file: 'backend/app/routers/admin.py',
  prefix: '/api/admin',
  auth: 'require_admin_elevated (所有端点)',
  endpoints: [
    { method: 'POST', path: '/invites',                    desc: '创建邀请码（secrets.token_urlsafe(16)，可选过期天数）' },
    { method: 'GET',  path: '/invites',                    desc: '列出所有邀请码（含 used_by 用户名）' },
    { method: 'GET',  path: '/users',                      desc: '列出所有用户（不含密码 hash/blobs）' },
    { method: 'POST', path: '/users/{id}/recovery-key',    desc: '生成用户恢复密钥（AES-GCM 加密存储）' },
    { method: 'POST', path: '/users/{id}/reset-with-recovery', desc: '管理员使用恢复密钥重置用户密码和 blob' },
  ],
};

// ─── providers.py ─────────────────────────────────────────────────────────
export const PROVIDERS_ROUTER = {
  file: 'backend/app/routers/providers.py',
  prefix: '/api/providers',
  auth: 'none (GET) / none (POST)',
  endpoints: [
    { method: 'GET',  path: '',         desc: '列出所有提供商（预设 + 从 models_cache.json 合并缓存的模型列表）' },
    { method: 'POST', path: '/models',  desc: '代理 GET /models → 过滤 chat 模型 → 缓存到 data/models_cache.json' },
  ],
  caching: {
    file: 'data/models_cache.json',
    format: '{ provider_id: ["model1", "model2", ...] }',
    lifecycle: '每次 fetch 追加合并（不删除旧模型），Docker 重启保留（data/ 是 volume）',
    noEncryption: '模型 ID 不涉及敏感数据，明文存储',
  },
  modelFiltering: {
    skipPrefixes: ['text-embedding', 'text-moderation', 'whisper-', 'tts-', 'dall-e', 'davinci', 'babbage', 'text-similarity'],
    skipContains: ['embedding', 'moderation', 'audio', 'whisper', 'tts', 'dall-e', 'transcription'],
  },
};

// ─── debug.py ─────────────────────────────────────────────────────────────
export const DEBUG_ROUTER = {
  file: 'backend/app/routers/debug.py',
  prefix: '/api/debug',
  auth: 'require_admin_elevated (REST), JWT query param (WebSocket)',
  restEndpoints: [
    { method: 'GET', path: '/data/characters',               desc: '所有角色的 card_text 明文' },
    { method: 'GET', path: '/data/worldbooks',                desc: '所有世界书的 entries_json 明文' },
    { method: 'GET', path: '/data/rooms',                     desc: '所有房间（config 仍加密）' },
    { method: 'GET', path: '/data/rooms/{id}/messages',       desc: '指定房间消息（content 仍加密）' },
    { method: 'GET', path: '/data/users',                     desc: '所有用户（无密码/blobs）' },
    { method: 'GET', path: '/data/state',                     desc: '系统状态（用户数/房间数/消息数/角色数）' },
  ],
  webSocket: {
    path: '/terminal',
    protocol: 'JSON messages: {type: "exec", code: "..."} → {type: "output"|"error", text: "..."}',
    builtinCommands: [
      '/sql <query>  — 只读 SQL（阻止 DROP/DELETE/UPDATE/INSERT/ALTER/CREATE）',
      '/state        — 系统状态',
      '/rooms [uid]  — 列出房间',
      '/users        — 列出用户',
      '/help         — 帮助',
    ],
    safetyCheck: 'AST 解析：阻止 os/subprocess/sys/shutil/socket/importlib 模块导入，阻止 exec/eval/compile/__import__/open 调用',
    timeout: '30s asyncio.wait_for per execution',
  },
};
