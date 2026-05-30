/**
 * backend-routers-data — 业务路由（房间/消息/接力/角色卡/世界书/用户）
 *
 * 涉及文件:
 *   backend/app/routers/rooms.py       房间 + 消息 CRUD
 *   backend/app/routers/relay.py       接力引擎 SSE 端点 + 消息删除
 *   backend/app/routers/characters.py  角色卡 CRUD
 *   backend/app/routers/worldbooks.py  世界书 CRUD + 导入
 *   backend/app/routers/users.py       用户信息 + blob + 改密码
 */

// ─── rooms.py ─────────────────────────────────────────────────────────────
export const ROOMS_ROUTER = {
  file: 'backend/app/routers/rooms.py',
  prefix: '/api/rooms',
  auth: 'get_current_user (所有端点)',
  endpoints: [
    { method: 'GET',    path: '',                       desc: '列出用户房间（id, name, created_at, updated_at）' },
    { method: 'POST',   path: '',                       desc: '创建房间（name + encrypted_config + config_iv）' },
    { method: 'GET',    path: '/{room_id}',             desc: '获取单个房间（全字段，含密文 config）' },
    { method: 'PUT',    path: '/{room_id}',             desc: '更新房间（name 可选，config 可选）' },
    { method: 'DELETE', path: '/{room_id}',             desc: '删除房间（级联删除消息）' },
    { method: 'GET',    path: '/{room_id}/messages',    desc: '列出房间消息（按 created_at ASC）' },
    { method: 'POST',   path: '/{room_id}/messages',    desc: '创建消息（role, speaker, encrypted content, iv）' },
  ],
  note: '房间名明文存储（列表展示），config 和消息内容均为密文',
};

// ─── relay.py ─────────────────────────────────────────────────────────────
export const RELAY_ROUTER = {
  file: 'backend/app/routers/relay.py',
  prefix: '/api/rooms',
  auth: 'get_current_user',
  endpoints: [
    { method: 'POST',   path: '/{room_id}/relay',           desc: '接力引擎 SSE 端点（流式）' },
    { method: 'DELETE', path: '/{room_id}/messages/{msg_id}', desc: '删除指定消息及之后所有消息' },
  ],
  relayFlow: [
    '1. 验证房间归属 + X-Api-Key header',
    '2. 从 body 获取解密的房间 config + history + 可选的 provider_id/base_url',
    '3. 从 DB 加载角色卡（card_text, model, temperature, avatar_url）',
    '4. 从 DB 加载世界书条目 → match_entries() / get_constant_entries()',
    '5. 解析 @mention → 覆盖 relay_order',
    '6. 异步执行 execute_relay() → Queue → SSE event stream',
    '7. 前端解析 SSE events: token / turn_done / round_done / error',
  ],
  sseEvents: [
    'event: token      → {speaker, delta}',
    'event: turn_done  → {speaker}',
    'event: round_done → {new_messages_count}',
    'event: error      → {speaker, error}',
  ],
  helperFunctions: [
    { name: 'parse_mention(text, names)', desc: '正则 @角色名 匹配 → 角色名或 None' },
  ],
  ssrfProtection: '自定义 base_url 仅允许 http/https scheme（urlparse 检查）',
};

// ─── characters.py ────────────────────────────────────────────────────────
export const CHARACTERS_ROUTER = {
  file: 'backend/app/routers/characters.py',
  prefix: '/api/characters',
  auth: 'get_current_user',
  schemas: {
    CharacterCreateRequest: { name: 'str', card_text: 'str', model: 'str=""', temperature: 'float=0.7', avatar_url: 'str=""' },
    CharacterUpdateRequest: '所有字段 Optional',
  },
  endpoints: [
    { method: 'GET',    path: '',           desc: '列出角色（不含 card_text，按 updated_at DESC）' },
    { method: 'POST',   path: '',           desc: '创建角色' },
    { method: 'GET',    path: '/{char_id}', desc: '获取单个角色（含 card_text）' },
    { method: 'PUT',    path: '/{char_id}', desc: '更新角色（字段级 Optional）' },
    { method: 'DELETE', path: '/{char_id}', desc: '删除角色' },
  ],
  note: '角色卡明文存储在服务端。列表端点不返回 card_text（减少传输量）',
};

// ─── worldbooks.py ────────────────────────────────────────────────────────
export const WORLDBOOKS_ROUTER = {
  file: 'backend/app/routers/worldbooks.py',
  prefix: '/api/worldbooks',
  auth: 'get_current_user',
  schemas: {
    WorldBookCreateRequest: { name: 'str', description: 'str=""', entries: 'list=[]' },
    WorldBookUpdateRequest: '所有字段 Optional',
  },
  endpoints: [
    { method: 'GET',    path: '',        desc: '列出世界书（id, name, description, created_at, updated_at）' },
    { method: 'POST',   path: '',        desc: '创建世界书' },
    { method: 'GET',    path: '/{wb_id}',desc: '获取世界书（含 entries 解析）' },
    { method: 'PUT',    path: '/{wb_id}',desc: '更新世界书（字段级 Optional，updated_at 刷新）' },
    { method: 'DELETE', path: '/{wb_id}',desc: '删除世界书' },
    { method: 'POST',   path: '/import', desc: '导入 Quill 格式世界书（同 create）' },
  ],
  note: 'entries 存储为 entries_json TEXT 列（JSON序列化），读取时 json.loads() 解析',
};

// ─── users.py ─────────────────────────────────────────────────────────────
export const USERS_ROUTER = {
  file: 'backend/app/routers/users.py',
  prefix: '/api/users',
  auth: 'get_current_user',
  endpoints: [
    { method: 'GET',  path: '/me',               desc: '返回用户信息（id, username, role, totp_enabled, passkey_enabled, passkey_only_enabled）' },
    { method: 'GET',  path: '/me/blob',           desc: '返回加密 blob（encrypted_blob, salt, iv）' },
    { method: 'PUT',  path: '/me/blob',           desc: '更新加密 blob（全量替换 salt+iv+blob）' },
    { method: 'POST', path: '/me/change-password',desc: '改密码：验证旧密码 → 更新 hash + 新 blob 加密' },
  ],
};
