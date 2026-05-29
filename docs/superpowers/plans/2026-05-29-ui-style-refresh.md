# UI Style Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Modernize the frontend with a dual-theme system (dark/light), collapsible sidebar, new chat bubble style, and consistent design tokens — while preserving all existing functionality.

**Architecture:** CSS custom properties define theme tokens on `[data-theme="dark"]` / `[data-theme="light"]` on the `<html>` element. Element Plus variables and Tailwind utilities both reference these tokens. Two composables (`useTheme`, `useSidebar`) manage state with localStorage persistence. Chat messages refactored to side-bar style in `ChatBubble.vue`, which `ChatView.vue` uses for all rendering.

**Tech Stack:** Vue 3 + Tailwind CSS 4 + Element Plus (existing). Inter font via Google Fonts CDN. No new dependencies.

---

### Task 1: Theme Tokens & Global Styles

**Files:**
- Modify: `frontend/index.html` — add Inter font link, update `<html>` and title
- Modify: `frontend/src/style.css` — replace 1-line import with full theme token system

- [ ] **Step 1: Update `index.html` with font link and theme data-attribute**

```html
<!doctype html>
<html lang="zh-CN" data-theme="dark">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
    <title>AI Group Roleplays</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

- [ ] **Step 2: Write `style.css` with theme tokens and Element Plus overrides**

```css
@import "tailwindcss";

/* ===== Theme Tokens ===== */
:root,
[data-theme="dark"] {
  --theme-bg: #0f172a;
  --theme-surface: #1e293b;
  --theme-surface-hover: #273548;
  --theme-border: #334155;
  --theme-border-light: #475569;
  --theme-text: #f1f5f9;
  --theme-text-secondary: #94a3b8;
  --theme-text-muted: #64748b;
  --theme-accent: #3b82f6;
  --theme-accent-hover: #2563eb;
  --theme-accent-gradient: linear-gradient(135deg, #3b82f6, #6366f1);
  --theme-accent-glow: 0 0 20px rgba(99, 102, 241, 0.35);
  --theme-success: #10b981;
  --theme-warning: #f59e0b;
  --theme-danger: #ef4444;
  --theme-chat-bg: #0f172a;
  --theme-sidebar-bg: #1e293b;
  --theme-header-bg: #1e293b;
  --theme-input-bg: #0f172a;
  --theme-card-bg: #1e293b;
}

[data-theme="light"] {
  --theme-bg: #f8fafc;
  --theme-surface: #ffffff;
  --theme-surface-hover: #f1f5f9;
  --theme-border: #e2e8f0;
  --theme-border-light: #cbd5e1;
  --theme-text: #0f172a;
  --theme-text-secondary: #475569;
  --theme-text-muted: #94a3b8;
  --theme-accent: #6366f1;
  --theme-accent-hover: #4f46e5;
  --theme-accent-gradient: linear-gradient(135deg, #6366f1, #8b5cf6);
  --theme-accent-glow: none;
  --theme-success: #10b981;
  --theme-warning: #f59e0b;
  --theme-danger: #ef4444;
  --theme-chat-bg: #f1f5f9;
  --theme-sidebar-bg: #ffffff;
  --theme-header-bg: #ffffff;
  --theme-input-bg: #ffffff;
  --theme-card-bg: #ffffff;
}

/* ===== Element Plus Theme Overrides ===== */
html {
  --el-color-primary: var(--theme-accent);
  --el-color-primary-light-3: color-mix(in srgb, var(--theme-accent), white 30%);
  --el-color-primary-light-5: color-mix(in srgb, var(--theme-accent), white 50%);
  --el-color-primary-light-7: color-mix(in srgb, var(--theme-accent), white 70%);
  --el-color-primary-light-9: color-mix(in srgb, var(--theme-accent), white 90%);
  --el-color-primary-dark-2: var(--theme-accent-hover);
  --el-color-success: var(--theme-success);
  --el-color-warning: var(--theme-warning);
  --el-color-danger: var(--theme-danger);
  --el-bg-color: var(--theme-surface);
  --el-bg-color-overlay: var(--theme-surface);
  --el-bg-color-page: var(--theme-bg);
  --el-text-color-primary: var(--theme-text);
  --el-text-color-regular: var(--theme-text-secondary);
  --el-text-color-secondary: var(--theme-text-muted);
  --el-text-color-placeholder: var(--theme-text-muted);
  --el-border-color: var(--theme-border);
  --el-border-color-light: var(--theme-border);
  --el-border-color-lighter: var(--theme-border);
  --el-fill-color-blank: var(--theme-input-bg);
  --el-fill-color-light: var(--theme-surface-hover);
  --el-mask-color: rgba(0, 0, 0, 0.6);
  font-family: 'Inter', 'Sarasa Gothic UI SC', system-ui, -apple-system, sans-serif;
  font-size: 14px;
  color: var(--theme-text);
  background-color: var(--theme-bg);
}

/* ===== Global Resets ===== */
body {
  margin: 0;
  background-color: var(--theme-bg);
  color: var(--theme-text);
}

/* Card overrides — flat, 6px radius, no shadow */
.el-card {
  border-radius: 6px !important;
  box-shadow: none !important;
  border: 1px solid var(--theme-border) !important;
  background: var(--theme-card-bg) !important;
}
.el-card__header {
  border-bottom: 1px solid var(--theme-border) !important;
  color: var(--theme-text);
}

/* Dialog overrides */
.el-dialog {
  border-radius: 8px !important;
  background: var(--theme-surface) !important;
}
.el-dialog__header {
  color: var(--theme-text) !important;
}
.el-dialog__body {
  color: var(--theme-text-secondary) !important;
}

/* Table overrides */
.el-table {
  --el-table-bg-color: var(--theme-card-bg) !important;
  --el-table-tr-bg-color: var(--theme-card-bg) !important;
  --el-table-header-bg-color: var(--theme-surface-hover) !important;
  --el-table-row-hover-bg-color: var(--theme-surface-hover) !important;
  --el-table-border-color: var(--theme-border) !important;
  --el-table-text-color: var(--theme-text) !important;
  --el-table-header-text-color: var(--theme-text-secondary) !important;
}

/* Menu overrides */
.el-menu {
  border-right: none !important;
}

/* Message box / dropdown */
.el-message-box {
  background: var(--theme-surface) !important;
  border-color: var(--theme-border) !important;
}
.el-dropdown__popper,
.el-popper {
  --el-bg-color-overlay: var(--theme-surface) !important;
}

/* Scrollbar styling */
::-webkit-scrollbar {
  width: 6px;
}
::-webkit-scrollbar-track {
  background: transparent;
}
::-webkit-scrollbar-thumb {
  background: var(--theme-border);
  border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
  background: var(--theme-border-light);
}

/* Neon glow utility (dark mode only) */
[data-theme="dark"] .glow-accent {
  box-shadow: var(--theme-accent-glow);
}
[data-theme="light"] .glow-accent {
  box-shadow: none;
}
```

- [ ] **Step 3: Verify dev server starts without errors**

Run: `cd frontend && npm run dev`
Expected: No CSS or build errors in terminal.

- [ ] **Step 4: Commit**

```bash
git add frontend/index.html frontend/src/style.css
git commit -m "feat: add theme tokens and global style overrides"
```

---

### Task 2: Theme Composable

**Files:**
- Create: `frontend/src/composables/useTheme.ts`

- [ ] **Step 1: Create `useTheme.ts`**

```typescript
import { ref, watch } from 'vue'

type Theme = 'dark' | 'light'

const STORAGE_KEY = 'theme'
const theme = ref<Theme>('dark')

function getSystemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

function applyTheme(t: Theme) {
  document.documentElement.setAttribute('data-theme', t)
}

export function useTheme() {
  // Initialize on first use
  if (theme.value === 'dark' && !document.documentElement.getAttribute('data-theme')) {
    const stored = localStorage.getItem(STORAGE_KEY) as Theme | null
    theme.value = stored || getSystemTheme()
    applyTheme(theme.value)
  }

  // Listen for system theme changes
  window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', (e) => {
    if (!localStorage.getItem(STORAGE_KEY)) {
      theme.value = e.matches ? 'light' : 'dark'
      applyTheme(theme.value)
    }
  })

  watch(theme, (t) => {
    applyTheme(t)
    localStorage.setItem(STORAGE_KEY, t)
  })

  function toggleTheme() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark'
  }

  function resetToSystem() {
    localStorage.removeItem(STORAGE_KEY)
    theme.value = getSystemTheme()
    applyTheme(theme.value)
  }

  return { theme, toggleTheme, resetToSystem }
}
```

- [ ] **Step 2: Verify the file compiles**

Run: `cd frontend && npx vue-tsc --noEmit 2>&1 | grep useTheme`
Expected: No output (no errors related to useTheme).

- [ ] **Step 3: Commit**

```bash
git add frontend/src/composables/useTheme.ts
git commit -m "feat: add useTheme composable for dark/light switching"
```

---

### Task 3: Sidebar Composable

**Files:**
- Create: `frontend/src/composables/useSidebar.ts`

- [ ] **Step 1: Create `useSidebar.ts`**

```typescript
import { ref } from 'vue'

const STORAGE_KEY = 'sidebar_collapsed'
const collapsed = ref(false)

export function useSidebar() {
  // Initialize from localStorage
  if (!collapsed.value) {
    collapsed.value = localStorage.getItem(STORAGE_KEY) === 'true'
  }

  function toggleSidebar() {
    collapsed.value = !collapsed.value
    localStorage.setItem(STORAGE_KEY, String(collapsed.value))
  }

  return { collapsed, toggleSidebar }
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/composables/useSidebar.ts
git commit -m "feat: add useSidebar composable for collapsible sidebar"
```

---

### Task 4: AppLayout — Theme Toggle + Collapsible Sidebar

**Files:**
- Modify: `frontend/src/components/AppLayout.vue` — complete rewrite of template + script

- [ ] **Step 1: Rewrite `AppLayout.vue`**

```vue
<template>
  <el-container class="h-screen">
    <!-- Sidebar -->
    <el-aside
      :width="collapsed ? '48px' : '220px'"
      class="sidebar-container"
      :class="{ collapsed }"
    >
      <div class="sidebar-header" :class="collapsed ? 'px-2 py-4' : 'px-4 py-4'">
        <span v-if="!collapsed" class="text-lg font-bold">AI Group RP</span>
        <span v-else class="text-lg font-bold text-center w-full block">AI</span>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        :collapse="collapsed"
        :collapse-transition="true"
      >
        <el-menu-item index="/">
          <el-icon><House /></el-icon>
          <template #title>仪表盘</template>
        </el-menu-item>
        <el-menu-item index="/rooms">
          <el-icon><ChatDotRound /></el-icon>
          <template #title>房间管理</template>
        </el-menu-item>
        <el-sub-menu index="library">
          <template #title>
            <el-icon><Collection /></el-icon>
            <span>角色库</span>
          </template>
          <el-menu-item index="/library/characters">角色卡</el-menu-item>
          <el-menu-item index="/library/worldbooks">世界书</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/providers">
          <el-icon><Connection /></el-icon>
          <template #title>提供商</template>
        </el-menu-item>
        <el-sub-menu v-if="auth.isAdmin" index="admin">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>系统管理</span>
          </template>
          <el-menu-item index="/admin/invites">邀请码</el-menu-item>
          <el-menu-item index="/admin/users">账号</el-menu-item>
        </el-sub-menu>
      </el-menu>

      <!-- Collapse toggle at bottom -->
      <div class="sidebar-toggle" @click="toggleSidebar">
        <el-icon :size="16">
          <DArrowLeft v-if="!collapsed" />
          <DArrowRight v-else />
        </el-icon>
      </div>
    </el-aside>

    <!-- Main area -->
    <el-container>
      <el-header class="header-bar">
        <span class="text-lg font-medium">{{ $route.meta.title || '' }}</span>
        <div class="flex items-center gap-3">
          <!-- Theme toggle -->
          <el-tooltip :content="theme === 'dark' ? '切换到亮色模式' : '切换到暗色模式'">
            <el-button :icon="theme === 'dark' ? Sunny : Moon" circle size="small" @click="toggleTheme" />
          </el-tooltip>
          <el-dropdown @command="handleCommand">
            <span class="cursor-pointer">{{ auth.isAdmin ? '管理员' : '用户' }} ▼</span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="account">个人设置</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useTheme } from '../composables/useTheme'
import { useSidebar } from '../composables/useSidebar'
import {
  House, ChatDotRound, Collection, Connection, Setting,
  DArrowLeft, DArrowRight, Sunny, Moon
} from '@element-plus/icons-vue'

const router = useRouter()
const auth = useAuthStore()
const { theme, toggleTheme } = useTheme()
const { collapsed, toggleSidebar } = useSidebar()

function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'account') {
    router.push('/settings/account')
  }
}
</script>

<style scoped>
.sidebar-container {
  background: var(--theme-sidebar-bg);
  border-right: 1px solid var(--theme-border);
  display: flex;
  flex-direction: column;
  transition: width 0.25s ease;
  overflow: hidden;
}

.sidebar-header {
  border-bottom: 1px solid var(--theme-border);
  color: var(--theme-text);
  white-space: nowrap;
}

.sidebar-container :deep(.el-menu) {
  flex: 1;
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: var(--theme-text-secondary);
  --el-menu-active-color: var(--theme-accent);
  --el-menu-hover-bg-color: var(--theme-surface-hover);
}

.sidebar-toggle {
  padding: 12px 0;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: var(--theme-text-muted);
  border-top: 1px solid var(--theme-border);
  transition: color 0.2s;
}
.sidebar-toggle:hover {
  color: var(--theme-text);
}

.header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--theme-header-bg);
  border-bottom: 1px solid var(--theme-border);
  color: var(--theme-text);
  padding: 0 20px;
  height: 56px;
}

.main-content {
  background: var(--theme-bg);
  color: var(--theme-text);
}
</style>
```

- [ ] **Step 2: Verify TypeScript compiles**

Run: `cd frontend && npx vue-tsc -b 2>&1 | head -20`
Expected: No errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/AppLayout.vue
git commit -m "feat: restyle AppLayout with theme toggle and collapsible sidebar"
```

---

### Task 5: ChatBubble — Side-Bar Style

**Files:**
- Modify: `frontend/src/components/ChatBubble.vue` — rewrite with side-bar style

- [ ] **Step 1: Rewrite `ChatBubble.vue`**

```vue
<template>
  <div :class="['chat-msg', isUser ? 'chat-msg-user' : 'chat-msg-ai']">
    <div v-if="!isUser" class="chat-avatar" :style="avatarStyle">
      <img v-if="avatarUrl" :src="avatarUrl" class="w-full h-full object-cover rounded-full" />
      <span v-else>{{ speaker?.charAt(0) || '?' }}</span>
    </div>
    <div class="chat-body">
      <div class="chat-meta">
        <span v-if="!isUser" class="chat-name" :style="{ color: nameColor }">{{ speaker }}</span>
        <span v-else class="chat-name chat-name-user">{{ speaker }}</span>
        <span v-if="showActions" class="chat-actions hidden group-hover:inline-flex">
          <el-button size="small" :icon="Refresh" circle @click="$emit('refresh')" :disabled="streaming" />
          <el-button size="small" :icon="Delete" circle type="danger" @click="$emit('delete')" :disabled="streaming" />
        </span>
      </div>
      <div class="chat-card" :class="isUser ? 'chat-card-user' : 'chat-card-ai'">
        {{ content }}<span v-if="streaming" class="animate-pulse">▌</span>
      </div>
    </div>
    <div v-if="isUser" class="chat-avatar chat-avatar-user">
      <span>U</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Refresh, Delete } from '@element-plus/icons-vue'

const props = defineProps<{
  speaker: string
  content: string
  role: string
  avatarUrl?: string
  streaming?: boolean
  showActions?: boolean
  borderColor?: string
  nameColor?: string
}>()

defineEmits(['refresh', 'delete'])

const isUser = computed(() => props.role === 'user')

const avatarStyle = computed(() => {
  if (props.avatarUrl) return {}
  const color = props.borderColor || '#6366f1'
  return { background: `linear-gradient(135deg, ${color}, color-mix(in srgb, ${color}, #a855f7 40%))` }
})
</script>

<style scoped>
.chat-msg {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}
.chat-msg-user {
  justify-content: flex-end;
}
.chat-msg-ai {
  justify-content: flex-start;
}

.chat-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-size: 13px;
  font-weight: 600;
  margin-top: 18px;
}
.chat-avatar-user {
  background: var(--theme-accent-gradient);
}

.chat-body {
  max-width: 480px;
  min-width: 0;
}

.chat-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.chat-name {
  font-size: 12px;
  font-weight: 600;
}
.chat-name-user {
  color: var(--theme-accent);
}
.chat-actions {
  display: inline-flex;
  gap: 4px;
}

.chat-card {
  padding: 10px 14px;
  border-radius: 6px;
  white-space: pre-wrap;
  font-size: 13px;
  line-height: 1.6;
}
.chat-card-ai {
  background: var(--theme-card-bg);
  border: 1px solid var(--theme-border);
  border-left: 3px solid v-bind("props.borderColor || 'var(--theme-accent)'");
  color: var(--theme-text);
}
.chat-card-user {
  background: var(--theme-surface);
  border: 1px solid var(--theme-border);
  border-right: 3px solid var(--theme-accent);
  color: var(--theme-text);
  text-align: left;
}
</style>
```

- [ ] **Step 2: Verify TypeScript compiles**

Run: `cd frontend && npx vue-tsc -b 2>&1 | head -20`
Expected: No errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ChatBubble.vue
git commit -m "feat: restyle ChatBubble with side-bar style"
```

---

### Task 6: ChatView — Integrate ChatBubble + Theme Styling

**Files:**
- Modify: `frontend/src/views/ChatView.vue` — replace inline chat rendering with `ChatBubble` component, update hardcoded colors

- [ ] **Step 1: Update ChatView template**

In the `<template>` section, replace the two inline message blocks (lines 20-62) with:

```html
<ChatBubble
  v-for="msg in messages"
  :key="msg.id || msg._key"
  :speaker="msg.speaker"
  :content="msg.content"
  :role="msg.role"
  :avatar-url="getAvatar(msg.speaker)"
  :streaming="msg._streaming"
  :show-actions="true"
  :border-color="getCharacterBorderColor(msg.speaker)"
  :name-color="getCharacterNameColor(msg.speaker)"
  @edit="msg.role === 'user' ? editUserMessage(msg) : editAiMessage(msg)"
  @refresh="refreshFromMessage(msg)"
  @delete="deleteFromMessage(msg)"
/>
```

- [ ] **Step 2: Add import and helper for character colors**

Add to imports:
```typescript
import ChatBubble from '../components/ChatBubble.vue'
```

Add helper function:
```typescript
const CHARACTER_COLORS = ['#6366f1', '#f59e0b', '#10b981', '#ec4899', '#06b6d4', '#8b5cf6', '#ef4444', '#14b8a6']

function getCharacterBorderColor(speaker: string): string {
  if (speaker === '用户') return 'var(--theme-accent)'
  const chars = Object.values(characterCardsMap) as any[]
  const idx = chars.findIndex((c: any) => c.name === speaker)
  return idx >= 0 ? CHARACTER_COLORS[idx % CHARACTER_COLORS.length] : '#6366f1'
}

function getCharacterNameColor(speaker: string): string {
  return getCharacterBorderColor(speaker)
}
```

- [ ] **Step 3: Restyle the chat area container**

Replace `class="flex-1 overflow-y-auto p-4 bg-gray-100 rounded-lg mb-4"` with:

```html
<div ref="chatArea" class="chat-area">
```

Add scoped style:
```css
.chat-area {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: var(--theme-chat-bg);
  border-radius: 6px;
  border: 1px solid var(--theme-border);
  margin-bottom: 16px;
}
```

- [ ] **Step 4: Update the ChatBubble to emit 'edit' event**

Modify `ChatBubble.vue` to add `edit` to the `defineEmits` and a new hover button:
```typescript
defineEmits(['edit', 'refresh', 'delete'])
```

Add `Edit` to the icons import in `ChatBubble.vue`:
```typescript
import { Edit, Refresh, Delete } from '@element-plus/icons-vue'
```

Add an Edit button in the `chat-actions` span in `ChatBubble.vue` template:
```html
<el-button size="small" :icon="Edit" circle @click="$emit('edit')" :disabled="streaming" />
```

- [ ] **Step 5: Verify TypeScript compiles and dev server works**

Run: `cd frontend && npm run build 2>&1 | tail -5`
Expected: Build success.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/ChatView.vue frontend/src/components/ChatBubble.vue
git commit -m "feat: integrate ChatBubble into ChatView with character colors"
```

---

### Task 7: Login/Register/Setup — Theme Styling

**Files:**
- Modify: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/views/RegisterView.vue`
- Modify: `frontend/src/views/SetupView.vue`

- [ ] **Step 1: Update LoginView background**

Replace `bg-gradient-to-br from-slate-900 to-slate-700` with theme-aware classes:
```html
<div class="flex items-center justify-center min-h-screen" style="background: var(--theme-bg)">
  <el-card class="w-96" style="background: var(--theme-card-bg); border: 1px solid var(--theme-border)">
```

Remove `text-blue-400` from the register link, replace with:
```html
<router-link to="/register" class="text-sm" style="color: var(--theme-accent)">没有账号？注册</router-link>
```

- [ ] **Step 2: Apply same pattern to RegisterView and SetupView**

Replace all `bg-gradient-to-br from-slate-900 to-slate-700` with `style="background: var(--theme-bg)"`.
Replace all `text-blue-400` with `style="color: var(--theme-accent)"`.

- [ ] **Step 3: Build and verify**

Run: `cd frontend && npm run build 2>&1 | tail -5`
Expected: Build success.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/LoginView.vue frontend/src/views/RegisterView.vue frontend/src/views/SetupView.vue
git commit -m "feat: theme-aware styling for auth pages"
```

---

### Task 8: Management Views — Theme Styling

**Files:**
- Modify: `frontend/src/views/RoomsView.vue` — replace hardcoded `bg-*` colors
- Modify: `frontend/src/views/CharactersView.vue`
- Modify: `frontend/src/views/WorldBooksView.vue`
- Modify: `frontend/src/views/ProvidersView.vue`
- Modify: `frontend/src/views/AccountView.vue`
- Modify: `frontend/src/views/AdminInvitesView.vue`
- Modify: `frontend/src/views/AdminUsersView.vue`
- Modify: `frontend/src/views/RoomSettingsView.vue`
- Modify: `frontend/src/views/DashboardView.vue`

- [ ] **Step 1: Search for hardcoded color classes**

Run: `grep -rn "bg-gray\|bg-blue\|bg-white\|bg-slate\|text-gray\|text-blue\|border-gray\|border-slate\|border-blue" frontend/src/views/ | head -40`

Expected: List of all hardcoded Tailwind color classes that need updating.

- [ ] **Step 2: Replace patterns across all views**

For each view file, apply these replacements:

| Old class | New approach |
|-----------|-------------|
| `bg-gray-50` / `bg-gray-100` | `style="background: var(--theme-bg)"` |
| `bg-white` | `style="background: var(--theme-card-bg)"` |
| `bg-blue-500` | `style="background: var(--theme-accent)"` |
| `text-gray-400` / `text-gray-500` | `style="color: var(--theme-text-muted)"` or `class` with `color: var(--theme-text-secondary)` |
| `text-gray-600` | `style="color: var(--theme-text-secondary)"` |
| `border-gray-*` | `style="border-color: var(--theme-border)"` |
| `text-blue-400` | `style="color: var(--theme-accent)"` |

For inline styles that reference theme tokens, prefer using Tailwind arbitrary values where possible:
```
style="background: var(--theme-surface)"
```

- [ ] **Step 3: Build and verify all views render**

Run: `cd frontend && npm run build 2>&1 | tail -5`
Expected: Build success.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/
git commit -m "feat: theme-aware styling for all management views"
```

---

### Task 9: Build, Deploy, and Smoke Test

**Files:** None (verification only)

- [ ] **Step 1: Full production build**

Run: `cd frontend && npm run build`
Expected: Clean build, no errors.

- [ ] **Step 2: Rebuild Docker**

Run: `docker rm -f ai-group-chat; cd .. && docker compose up -d --build`
Expected: Container starts successfully.

- [ ] **Step 3: Smoke test dark mode**

1. Open `http://localhost:8000` in browser
2. Verify dark theme is applied (dark sidebar, dark content area)
3. Verify login page has dark background
4. Log in, verify sidebar is full-width with labels
5. Navigate to chat, verify side-bar message style with character colors

- [ ] **Step 4: Smoke test light mode**

1. Click sun/moon toggle in header
2. Verify light theme is applied (white sidebar, light content area)
3. Verify all pages render correctly in light mode

- [ ] **Step 5: Smoke test sidebar collapse**

1. Click the arrow at bottom of sidebar
2. Verify sidebar collapses to 48px icon-only mode
3. Click again, verify it expands back
4. Refresh page, verify preference is preserved

- [ ] **Step 6: Commit final version tag**

```bash
git tag -a v1.2 -m "v1.2 - UI style refresh with dual theme"
```
