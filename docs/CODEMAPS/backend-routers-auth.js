/**
 * backend-routers-auth — 认证路由（注册/登录/TOTP/Passkey/SSH/Setup）
 *
 * 涉及文件:
 *   backend/app/routers/auth.py     密码登录注册 TOTP 管理员升级 恢复密钥
 *   backend/app/routers/passkey.py  WebAuthn/Passkey 注册 认证 passkey-only
 *   backend/app/routers/ssh_auth.py SSH 密钥 challenge-response 认证
 *   backend/app/routers/setup.py    首次管理员初始化
 */

// ─── auth.py ──────────────────────────────────────────────────────────────
export const AUTH_ROUTER = {
  file: 'backend/app/routers/auth.py',
  prefix: '/api/auth',
  endpoints: [
    { method: 'POST', path: '/register',                 auth: 'none',        desc: '邀请码注册，创建用户（密码+加密blob），返回JWT' },
    { method: 'POST', path: '/login',                    auth: 'none',        desc: '密码登录 → JWT + 加密blob' },
    { method: 'POST', path: '/login/totp',               auth: 'none',        desc: 'TOTP 登录 → JWT' },
    { method: 'POST', path: '/totp/setup',               auth: 'get_current_user', desc: '验证并启用 TOTP' },
    { method: 'GET',  path: '/totp/uri',                 auth: 'get_current_user', desc: '生成 TOTP secret + URI' },
    { method: 'POST', path: '/admin/upgrade',            auth: 'get_current_user (admin)', desc: '管理员身份升级（password/totp/passkey 二次验证）→ elevated JWT' },
    { method: 'POST', path: '/passkey/elevation/options',auth: 'get_current_user (admin)', desc: '管理员 passkey 升级挑战' },
    { method: 'POST', path: '/recovery',                 auth: 'none',        desc: '用户自助恢复（恢复密钥 + 新blob）' },
  ],
  sharedState: '_elevation_challenges: dict[str, bytes] — key: "elevate:{user_id}"',
};

// ─── passkey.py ───────────────────────────────────────────────────────────
export const PASSKEY_ROUTER = {
  file: 'backend/app/routers/passkey.py',
  prefix: '/api/auth',
  endpoints: [
    { method: 'POST', path: '/passkey/register/options',   auth: 'get_current_user', desc: '生成 WebAuthn 注册选项（rp_id, challenge, exclude_credentials）' },
    { method: 'POST', path: '/passkey/register/verify',    auth: 'get_current_user', desc: '验证注册响应，存储 credential（id+publicKey+signCount）到 passkey_credentials JSON' },
    { method: 'POST', path: '/passkey/login/options',      auth: 'none',             desc: '生成认证选项。username 为空→usernameless（返回所有启用的 credential）' },
    { method: 'POST', path: '/passkey/login/verify',       auth: 'none',             desc: '验证认证响应→JWT。支持username-based和usernameless两种flow' },
    { method: 'POST', path: '/passkey-only/enable',        auth: 'get_current_user', desc: '启用 passkey-only 登录（存储加密的 blob key）' },
    { method: 'POST', path: '/passkey-only/disable',       auth: 'get_current_user', desc: '禁用 passkey-only 登录' },
  ],
  sharedState: '_pending_challenges: dict — key: "reg:{user_id}" or "auth:{username}" or "auth:"',
  helperFunctions: [
    { name: '_b64url_encode(data)',   desc: 'base64url 编码，去填充' },
    { name: '_b64url_decode(s)',      desc: 'base64url 解码，自动补填充' },
    { name: '_get_origin(request)',   desc: '从 X-Forwarded-Proto/Host 推导 origin，兼容 Nginx 代理' },
  ],
  keyConfig: {
    rp_name: '"AI Group Roleplays"',
    resident_key: 'ResidentKeyRequirement.REQUIRED',
    user_verification: 'UserVerificationRequirement.PREFERRED',
  },
};

// ─── ssh_auth.py ──────────────────────────────────────────────────────────
export const SSH_AUTH_ROUTER = {
  file: 'backend/app/routers/ssh_auth.py',
  prefix: '/api/auth',
  endpoints: [
    { method: 'POST',   path: '/ssh/register',          auth: 'get_current_user (admin)', desc: '注册 SSH 公钥' },
    { method: 'GET',    path: '/ssh/keys',               auth: 'get_current_user',          desc: '列出已注册的 SSH 密钥（不含 key_content）' },
    { method: 'DELETE', path: '/ssh/keys/{fingerprint}', auth: 'get_current_user',          desc: '按指纹删除 SSH 密钥' },
    { method: 'POST',   path: '/ssh/challenge',          auth: 'none',                      desc: '请求 challenge nonce（按指纹查找用户）' },
    { method: 'POST',   path: '/ssh/verify',             auth: 'none',                      desc: '验证签名 → 签发 elevated admin JWT' },
  ],
  sharedState: '_ssh_challenges: dict — key: fingerprint, value: {challenge, user_id}',
};

// ─── setup.py ─────────────────────────────────────────────────────────────
export const SETUP_ROUTER = {
  file: 'backend/app/routers/setup.py',
  prefix: '/api/setup',
  endpoints: [
    { method: 'GET',  path: '/status', desc: '检查是否已有 admin（首次安装检测）' },
    { method: 'POST', path: '/init',   desc: '使用一次性 setup token 创建首个 admin 用户 → 返回 JWT' },
  ],
  note: 'first_admin_token 在 main.py lifespan 中自动生成，输出到控制台',
};
