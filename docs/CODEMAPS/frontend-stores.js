/**
 * frontend-stores + composables — 状态管理与组合式函数
 *
 * 涉及文件:
 *   frontend/src/stores/auth.ts     认证状态（JWT + role）
 *   frontend/src/stores/crypto.ts   端到端加密状态（AES 密钥 + blob）
 *   frontend/src/composables/useApi.ts       API 请求封装
 *   frontend/src/composables/useResponsive.ts 响应式检测
 *   frontend/src/composables/useSidebar.ts   侧边栏状态
 *   frontend/src/composables/useTheme.ts     主题切换
 */

// ─── stores/auth.ts ───────────────────────────────────────────────────────
export const AUTH_STORE = {
  file: 'frontend/src/stores/auth.ts',
  type: 'Pinia defineStore("auth")',
  state: {
    token: 'sessionStorage["jwt"]',
    role: 'sessionStorage["role"]',
  },
  actions: [
    { name: 'setAuth(token, role)',   desc: '写入 sessionStorage + 更新 ref' },
    { name: 'logout()',   desc: '清除 sessionStorage(jwt, role, derived_key) + localStorage(encrypted_blob, salt, iv)' },
  ],
  getters: {
    isLoggedIn: '!!token.value',
    isAdmin: 'role.value === "admin"',
  },
};

// ─── stores/crypto.ts ─────────────────────────────────────────────────────
export const CRYPTO_STORE = {
  file: 'frontend/src/stores/crypto.ts',
  type: 'Pinia defineStore("crypto")',
  purpose: '浏览器端端到端加密 — PBKDF2 + AES-256-GCM',
  keyFunctions: [
    { name: 'deriveKey(password, salt)',         desc: 'PBKDF2(100k iterations, SHA-256) → AES-256-GCM CryptoKey' },
    { name: 'encrypt(plaintext, key)',           desc: 'AES-GCM 加密 → {encrypted: base64, iv: base64}' },
    { name: 'decrypt(encryptedBase64, iv, key)', desc: 'AES-GCM 解密 → UTF-8 字符串' },
    { name: 'unlock(password, salt, iv, blob)',  desc: '登录：deriveKey → 存储 key 到 sessionStorage → 解密 blob → JSON.parse → 返回数据' },
    { name: 'unlockWithBlobKey(b64, salt, iv, blob)', desc: 'Passkey-only 登录：从 base64 导入 AES key → 解密 blob' },
    { name: 'tryRestore()',                       desc: '从 sessionStorage 恢复 derivedKey → 解密 localStorage 的 blob → 返回数据。刷新页面后恢复' },
    { name: 'encryptData(data)',                   desc: 'JSON.stringify → encrypt → {encrypted, iv}' },
    { name: 'exportBlobKey()',                     desc: '导出 raw AES key 为 base64 → passkey-only 启用时传给服务端' },
    { name: 'createEmptyBlob(password)',           desc: '注册/恢复密钥时创建空加密 blob' },
  ],
  storage: {
    sessionStorage: ['derived_key (raw AES key base64)'],
    localStorage: ['encrypted_blob', 'salt', 'iv'],
  },
  constants: {
    PBKDF2_ITERATIONS: 100_000,
    PBKDF2_HASH: 'SHA-256',
    AES_MODE: 'AES-GCM',
    AES_KEY_LENGTH: 256,
    IV_LENGTH: '12 bytes',
    SALT_LENGTH: '16 bytes',
  },
};

// ─── composables/useApi.ts ────────────────────────────────────────────────
export const USE_API = {
  file: 'frontend/src/composables/useApi.ts',
  purpose: 'API 请求封装（自动附加 JWT + 401 处理）',
  keyFunction: 'request(path, options?) → fetch() → 自动 Content-Type + Authorization Bearer → 401→logout→跳转登录 → 非ok→解析err.detail',
  baseURL: '/api',
};

// ─── composables/useResponsive.ts ─────────────────────────────────────────
export const USE_RESPONSIVE = {
  file: 'frontend/src/composables/useResponsive.ts',
  purpose: '三模式响应式检测',
  exports: ['isMobile (<768px)', 'hasTouch (触摸屏)', 'navMode ("sidebar"|"tabbar"|"drawer")'],
};

// ─── composables/useSidebar.ts ────────────────────────────────────────────
export const USE_SIDEBAR = {
  file: 'frontend/src/composables/useSidebar.ts',
  purpose: '桌面端侧边栏折叠状态',
  exports: ['collapsed', 'toggle()'],
};

// ─── composables/useTheme.ts ──────────────────────────────────────────────
export const USE_THEME = {
  file: 'frontend/src/composables/useTheme.ts',
  purpose: '亮/暗主题切换（CSS 变量）',
  exports: ['isDark', 'toggle()'],
};
