/**
 * frontend-core — 前端入口、路由、构建配置
 *
 * 涉及文件:
 *   frontend/src/main.ts          Vue 应用入口
 *   frontend/src/App.vue          根组件（安全上下文检查）
 *   frontend/src/router/index.ts  Vue Router 路由表
 *   frontend/src/style.css        全局样式 + CSS 变量主题
 *   frontend/vite.config.ts       Vite 构建配置
 *   frontend/package.json         依赖与脚本
 */

// ─── main.ts ──────────────────────────────────────────────────────────────
export const MAIN_TS = {
  file: 'frontend/src/main.ts',
  purpose: 'Vue 3 应用入口',
  setup: ['createApp(App)', 'use(pinia)', 'use(router)', 'use(ElementPlus)', 'mount(\'#app\')'],
};

// ─── App.vue ──────────────────────────────────────────────────────────────
export const APP_VUE = {
  file: 'frontend/src/App.vue',
  purpose: '根组件 — Web Crypto API 安全上下文检查',
  behavior: 'isSecureContext 为 false 时显示阻断页（提示需要 HTTPS/localhost），否则渲染 <router-view>',
};

// ─── router/index.ts ──────────────────────────────────────────────────────
export const ROUTER = {
  file: 'frontend/src/router/index.ts',
  mode: 'createWebHistory()',
  routes: [
    { path: '/login',                 component: 'LoginView',         meta: { requiresAuth: false } },
    { path: '/register',              component: 'RegisterView',      meta: { requiresAuth: false } },
    { path: '/setup',                 component: 'SetupView',         meta: { requiresAuth: false } },
    { path: '/',                       component: 'DashboardView',    meta: { requiresAuth: true } },
    { path: '/rooms',                  component: 'RoomsView',        meta: { requiresAuth: true } },
    { path: '/rooms/:id',             component: 'ChatView',          meta: { requiresAuth: true } },
    { path: '/rooms/:id/settings',    component: 'RoomSettingsView',  meta: { requiresAuth: true } },
    { path: '/library/characters',    component: 'CharactersView',    meta: { requiresAuth: true } },
    { path: '/library/worldbooks',    component: 'WorldBooksView',    meta: { requiresAuth: true } },
    { path: '/providers',             component: 'ProvidersView',     meta: { requiresAuth: true } },
    { path: '/settings/account',      component: 'AccountView',       meta: { requiresAuth: true } },
    { path: '/admin/invites',         component: 'AdminInvitesView',  meta: { requiresAuth: true, requireAdmin: true } },
    { path: '/admin/users',           component: 'AdminUsersView',    meta: { requiresAuth: true, requireAdmin: true } },
  ],
  guards: 'beforeEach → 检查 token + derived_key 完整性，缺失→跳转登录页，非 admin→跳转首页',
};

// ─── style.css ────────────────────────────────────────────────────────────
export const STYLE = {
  file: 'frontend/src/style.css',
  purpose: '全局样式 + CSS 变量主题（亮/暗双模式）',
  themes: ['light (default)', 'dark (prefers-color-scheme)'],
  variables: [
    '--theme-bg / --theme-surface / --theme-card-bg',
    '--theme-text / --theme-text-muted / --theme-text-secondary',
    '--theme-accent / --theme-danger',
    '--theme-border / --theme-input-bg / --theme-chat-bg',
    '--theme-surface-hover',
  ],
  mobile: '@media (max-width: 768px) — Dialog 全屏，表格隐藏等',
};

// ─── vite.config.ts ───────────────────────────────────────────────────────
export const VITE_CONFIG = {
  file: 'frontend/vite.config.ts',
  plugins: ['@vitejs/plugin-vue', '@tailwindcss/vite'],
  devProxy: { '/api': 'http://localhost:8000' },
  build: { outDir: 'dist' },
};

// ─── package.json ─────────────────────────────────────────────────────────
export const PACKAGE_JSON = {
  file: 'frontend/package.json',
  keyDeps: {
    runtime: ['vue', 'vue-router', 'pinia', 'element-plus', '@element-plus/icons-vue'],
    build: ['typescript', 'vite', 'vue-tsc', 'tailwindcss', '@tailwindcss/vite'],
  },
  scripts: {
    dev: 'vite',
    build: 'vue-tsc -b && vite build',
    preview: 'vite preview',
  },
};
