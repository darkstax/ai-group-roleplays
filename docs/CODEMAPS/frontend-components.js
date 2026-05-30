/**
 * frontend-utils + components — 浏览器端工具 + 通用组件
 *
 * 涉及文件:
 *   frontend/src/utils/webauthn.ts     WebAuthn/Passkey 浏览器 API 封装
 *   frontend/src/utils/auth.ts         认证挂钩
 *   frontend/src/components/AppLayout.vue      主布局（侧边栏/移动TabBar/Drawer）
 *   frontend/src/components/ChatBubble.vue     聊天气泡组件
 *   frontend/src/components/ProviderDetail.vue 服务商详情面板
 *   frontend/src/components/MobileDrawer.vue   移动端抽屉导航
 *   frontend/src/components/MobileTabBar.vue   移动端底部导航
 *   frontend/src/components/HelloWorld.vue     占位组件（未使用）
 */

// ─── utils/webauthn.ts ────────────────────────────────────────────────────
export const WEBAUTHN_UTILS = {
  file: 'frontend/src/utils/webauthn.ts',
  purpose: 'WebAuthn 浏览器 API 封装（base64url ↔ ArrayBuffer 转换）',
  exports: [
    { name: 'registerPasskey(optionsFromServer)', desc: 'navigator.credentials.create({publicKey}) → 转换 ArrayBuffer → JSON' },
    { name: 'loginWithPasskey(optionsFromServer)', desc: 'navigator.credentials.get({publicKey}) → 转换 ArrayBuffer → JSON' },
  ],
  helperFunctions: [
    { name: 'base64urlToBuffer(s)',               desc: 'base64url → ArrayBuffer' },
    { name: 'bufferToBase64url(buf)',             desc: 'ArrayBuffer → base64url' },
    { name: 'transformCredentialForServer(cred)', desc: '浏览器 credential → 服务器 JSON 格式' },
    { name: 'transformOptionsFromServer(opts)',   desc: '服务器 JSON options → 浏览器 PublicKeyCredential 格式' },
  ],
  errorMapping: {
    NotAllowedError: '用户取消操作或超时',
    default: 'Passkey 操作失败',
  },
};

// ─── utils/auth.ts ────────────────────────────────────────────────────────
export const AUTH_UTILS = {
  file: 'frontend/src/utils/auth.ts',
  purpose: '认证相关的轻量工具（目前主要为类型定义和辅助函数）',
};

// ─── components/AppLayout.vue ─────────────────────────────────────────────
export const APP_LAYOUT = {
  file: 'frontend/src/components/AppLayout.vue',
  purpose: '应用主布局容器',
  modes: {
    sidebar: '桌面端 >768px: 左侧可折叠侧边栏 + 右侧内容区',
    tabbar: '移动端触摸屏: 底部 TabBar 导航',
    drawer: '桌面窄屏 <768px: 汉堡菜单 → Drawer 滑出',
  },
  navItems: [
    { route: '/',                label: '仪表盘',    icon: 'HomeFilled' },
    { route: '/rooms',          label: '房间',       icon: 'ChatDotRound' },
    { route: '/library/characters', label: '角色卡', icon: 'UserFilled' },
    { route: '/library/worldbooks', label: '世界书', icon: 'Collection' },
    { route: '/providers',      label: '服务商',     icon: 'Setting' },
    { route: '/settings/account', label: '账户',     icon: 'User' },
  ],
  adminItems: [
    { route: '/admin/invites',  label: '邀请码',     icon: 'Key' },
    { route: '/admin/users',    label: '用户管理',   icon: 'Avatar' },
  ],
  dependency: 'useResponsive().navMode → 决定渲染模式',
};

// ─── components/ChatBubble.vue ────────────────────────────────────────────
export const CHAT_BUBBLE = {
  file: 'frontend/src/components/ChatBubble.vue',
  purpose: '聊天气泡组件 — 支持角色识别、编辑、删除、刷新',
  props: ['speaker', 'content', 'role(用户/角色名)', 'avatarUrl', 'streaming', 'showActions', 'borderColor', 'nameColor'],
  actions: ['编辑（用户/ AI 消息）', '刷新（从此消息重新接力）', '删除（此消息及之后）'],
  style: '侧边栏样式 — 角色名左侧色条 + 头像 + 说话人头衔',
};

// ─── components/ProviderDetail.vue ────────────────────────────────────────
export const PROVIDER_DETAIL = {
  file: 'frontend/src/components/ProviderDetail.vue',
  purpose: '服务商详情面板 — Base URL / API Key / 模型列表管理',
  props: ['provider', 'apiKey'],
  emits: ['save(apiKey)', 'delete', 'update:models(models[])'],
  features: [
    'API Key 输入 + 保存（失焦自动保存）',
    '"从 API 获取" 按钮 → POST /providers/models → 合并模型列表',
    '手动添加模型 ID',
    '已选模型 checkbox 列表（API来源 + 手动来源标签）',
  ],
};

// ─── components/MobileDrawer.vue + MobileTabBar.vue ───────────────────────
export const MOBILE_COMPONENTS = {
  MobileDrawer: { file: 'frontend/src/components/MobileDrawer.vue', desc: '窄屏汉堡菜单 → Drawer 滑出导航', usedFor: 'navMode==="drawer"' },
  MobileTabBar:  { file: 'frontend/src/components/MobileTabBar.vue',  desc: '底部固定 TabBar（5 个主要页面）', usedFor: 'navMode==="tabbar"' },
};
