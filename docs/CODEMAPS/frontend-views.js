/**
 * frontend-views — 页面组件
 *
 * 涉及文件: frontend/src/views/*.vue (14 个页面)
 */

export const VIEWS = {
  // ─── 认证相关 ─────────────────────────────────────────────────
  LoginView: {
    file: 'frontend/src/views/LoginView.vue',
    path: '/login',
    features: [
      '密码登录 → POST /auth/login → JWT + 解密blob',
      'Passkey 登录（usernameless 流程）→ POST /auth/passkey/login/options → loginWithPasskey() → POST /auth/passkey/login/verify',
      'Passkey-only 模式：服务器返回 blob_key → crypto.unlockWithBlobKey() 直接解锁',
      '非 passkey-only：验证成功后弹出密码输入框 → crypto.unlock() 解锁',
      '忘记密码 → 恢复密钥对话框',
    ],
    state: 'password, username, showPasswordPrompt, showRecovery',
  },

  RegisterView: {
    file: 'frontend/src/views/RegisterView.vue',
    path: '/register',
    features: ['邀请码注册', 'crypto.createEmptyBlob() → POST /auth/register → JWT + 跳转登录'],
  },

  SetupView: {
    file: 'frontend/src/views/SetupView.vue',
    path: '/setup?token=...',
    features: ['首次管理员初始化', '一次性的 setup token', '创建 admin 用户 → 自动登录'],
  },

  // ─── 主要功能页 ──────────────────────────────────────────────
  DashboardView: {
    file: 'frontend/src/views/DashboardView.vue',
    path: '/',
    features: ['欢迎页/概览仪表盘'],
  },

  RoomsView: {
    file: 'frontend/src/views/RoomsView.vue',
    path: '/rooms',
    features: ['房间列表（桌面表格 + 手机卡片）', '创建房间（含加密 config 初始化）', '删除房间'],
  },

  ChatView: {
    file: 'frontend/src/views/ChatView.vue',
    path: '/rooms/:id',
    features: [
      '聊天界面（SSE 流式接收 AI 回复）',
      '供应商选择器 + 思维模式开关',
      '@mention 指定角色回复',
      '编辑用户/AI 消息',
      '从指定消息重新接力',
      '删除消息及之后',
      '移动端适配（header 简化 + 更多菜单）',
    ],
    sseHandling: 'fetch → ReadableStream reader → 按行解析 event:/data: → 实时追加 token 到消息列表 → turn_done 标记结束 → round_done 保存到DB',
  },

  RoomSettingsView: {
    file: 'frontend/src/views/RoomSettingsView.vue',
    path: '/rooms/:id/settings',
    features: [
      '基础设置（房间名称）',
      '角色多选 + 接力顺序拖拽',
      '角色级别模型覆盖（下拉选择，含全局模型列表）',
      '供应商选择器 + 房间级别模型下拉',
      '世界书绑定（多选）',
      '系统提示词',
      '接力设置（自动接力开关、历史深度、AI模型）',
      '思维模式（开关 + 强度选择）',
    ],
    modelSource: 'allProviders → 按 selected provider_id 筛选 allModels → 角色级用 allModelsGlobal',
  },

  // ─── 资源管理页 ──────────────────────────────────────────────
  CharactersView: {
    file: 'frontend/src/views/CharactersView.vue',
    path: '/library/characters',
    features: [
      '角色卡列表（桌面表格 + 手机卡片）',
      '新建/编辑角色（对话框：名称、头像URL、模型下拉、温度滑块、Markdown card_text）',
      '从文件导入（.txt/.md）',
      '模型下拉 → 从 /providers 缓存模型 + 已有角色模型 合并',
    ],
  },

  WorldBooksView: {
    file: 'frontend/src/views/WorldBooksView.vue',
    path: '/library/worldbooks',
    features: [
      '世界书列表 + 新建/删除',
      '导入 JSON（支持标准格式 + SillyTavern 格式自动解包）',
      '导出 JSON',
      '条目编辑：折叠面板 + 关键词管理 + 常驻/注入位置/启用开关',
      '条目搜索过滤',
    ],
  },

  // ─── 设置页 ──────────────────────────────────────────────────
  ProvidersView: {
    file: 'frontend/src/views/ProvidersView.vue',
    path: '/providers',
    features: [
      '左右分栏：供应商导航 + 详情面板',
      '预设供应商列表（从 /providers 加载）',
      '自定义供应商（添加/删除 → 加密存储到用户 blob）',
      'API Key 管理（加密存储）',
      '模型获取（POST /providers/models → 缓存到 models_cache.json）',
    ],
  },

  AccountView: {
    file: 'frontend/src/views/AccountView.vue',
    path: '/settings/account',
    features: [
      '用户信息展示（用户名、角色、TOTP 状态）',
      '修改密码（验证旧密码 → 重新加密 blob → 更新本地 session）',
      'TOTP 设置（生成 URI → 扫码 → 验证码确认）',
      'Passkey 注册 + Passkey-Only 开关',
      'SSH 密钥管理（管理员专属：注册/删除公钥）',
    ],
  },

  // ─── 管理页 ──────────────────────────────────────────────────
  AdminInvitesView: {
    file: 'frontend/src/views/AdminInvitesView.vue',
    path: '/admin/invites',
    features: ['创建邀请码（可选过期天数）', '邀请码列表（含使用状态+使用者）'],
    authRequired: 'elevated admin',
  },

  AdminUsersView: {
    file: 'frontend/src/views/AdminUsersView.vue',
    path: '/admin/users',
    features: ['用户列表', '生成恢复密钥', '使用恢复密钥重置用户密码'],
    authRequired: 'elevated admin',
  },
};
