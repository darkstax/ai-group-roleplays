# 手机端 UI + 热更新 + 供应商窗口优化 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 AI Group Roleplays 添加响应式手机端 UI、前后端解耦热更新机制、供应商窗口左右分栏优化

**Architecture:** 三个功能组共享同一前端代码库但相互独立。功能 1（手机端）在 AppLayout 层做三模式切换；功能 2（热更新）在 debug.py 新增 3 个 REST 端点 + 客户端 CLI 工具；功能 3（供应商）重写 ProvidersView + 新增后端模型代理端点。不涉及数据库变更。

**Tech Stack:** Vue 3 + TypeScript + Vite + Element Plus + Tailwind CSS 4（前端），Python 3.12 + FastAPI + aiosqlite + httpx（后端），Docker Compose + Nginx（部署）

---

## 文件结构

### 功能 1：手机端 UI

| 文件 | 变更 | 职责 |
|------|------|------|
| `frontend/src/composables/useResponsive.ts` | 新增 | 响应式检测：isMobile / hasTouch / navMode |
| `frontend/src/components/AppLayout.vue` | 修改 | 三模式布局切换（sidebar/tabbar/drawer） |
| `frontend/src/components/MobileTabBar.vue` | 新增 | 底部 TabBar（触摸设备） |
| `frontend/src/components/MobileDrawer.vue` | 新增 | 汉堡菜单抽屉（非触摸窄屏） |
| `frontend/src/views/ChatView.vue` | 修改 | 手机端简化 header + `…` 更多菜单 |
| `frontend/src/views/RoomsView.vue` | 修改 | `v-if="isMobile"` 切换卡片列表 |
| `frontend/src/views/CharactersView.vue` | 修改 | 同上 |
| `frontend/src/views/WorldBooksView.vue` | 修改 | 同上 |
| `frontend/src/views/AdminInvitesView.vue` | 修改 | 同上 |
| `frontend/src/views/AdminUsersView.vue` | 修改 | 同上 |
| `frontend/src/style.css` | 修改 | 响应式 CSS 变量 + Dialog 全屏 |

### 功能 2：热更新

| 文件 | 变更 | 职责 |
|------|------|------|
| `backend/app/routers/debug.py` | 修改 | 新增 3 个前端管理端点 |
| `backend/app/models.py` | 修改 | 新增 `ModelFetchRequest` / `FrontendStatusResponse` |
| `tools/frontend_deploy.py` | 新增 | 前端热部署 CLI 工具 |

### 功能 3：供应商优化

| 文件 | 变更 | 职责 |
|------|------|------|
| `frontend/src/views/ProvidersView.vue` | 重写 | 左右分栏布局 |
| `frontend/src/components/ProviderDetail.vue` | 新增 | 右侧详情面板（含模型自动发现） |
| `backend/app/routers/providers.py` | 修改 | 新增 `POST /models` 代理端点 |
| `backend/app/models.py` | 修改 | 新增 `ModelFetchRequest` |

---

## 功能 1：手机端 UI 自适应

### Task 1.0: useResponsive composable

**Files:**
- Create: `frontend/src/composables/useResponsive.ts`

- [ ] **Step 1: 创建 useResponsive.ts**

```typescript
import { ref, computed, onMounted, onUnmounted } from 'vue'

const MOBILE_BREAKPOINT = 768

const width = ref(window.innerWidth)
const hasTouch = ref(false)

function onResize() {
  width.value = window.innerWidth
}

export function useResponsive() {
  onMounted(() => {
    hasTouch.value = window.matchMedia('(pointer: coarse)').matches
    window.addEventListener('resize', onResize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', onResize)
  })

  const isMobile = computed(() => width.value < MOBILE_BREAKPOINT)

  type NavMode = 'sidebar' | 'tabbar' | 'drawer'
  const navMode = computed<NavMode>(() => {
    if (!isMobile.value) return 'sidebar'
    if (hasTouch.value) return 'tabbar'
    return 'drawer'
  })

  return { isMobile, hasTouch, navMode, MOBILE_BREAKPOINT }
}
```

- [ ] **Step 2: 验证编译**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -10
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/composables/useResponsive.ts
git commit -m "feat: add useResponsive composable for mobile detection"
```

---

### Task 1.1: MobileTabBar 组件

**Files:**
- Create: `frontend/src/components/MobileTabBar.vue`

- [ ] **Step 1: 创建 MobileTabBar.vue**

```vue
<template>
  <nav class="tabbar">
    <router-link
      v-for="tab in tabs"
      :key="tab.path"
      :to="tab.path"
      class="tab-item"
      :class="{ active: $route.path === tab.path || (tab.activeIf && tab.activeIf($route.path)) }"
    >
      <el-icon :size="20"><component :is="tab.icon" /></el-icon>
      <span class="tab-label">{{ tab.label }}</span>
    </router-link>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useAuthStore } from '../stores/auth'
import { House, ChatDotRound, Collection, Setting } from '@element-plus/icons-vue'

const auth = useAuthStore()

interface Tab {
  path: string
  label: string
  icon: any
  activeIf?: (path: string) => boolean
}

const tabs = computed<Tab[]>(() => {
  const items: Tab[] = [
    { path: '/', label: '仪表盘', icon: House },
    { path: '/rooms', label: '房间', icon: ChatDotRound },
    {
      path: '/library/characters',
      label: '角色库',
      icon: Collection,
      activeIf: (p: string) => p.startsWith('/library'),
    },
    { path: '/settings/account', label: '设置', icon: Setting },
  ]
  return items
})
</script>

<style scoped>
.tabbar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 56px;
  background: var(--theme-sidebar-bg);
  border-top: 1px solid var(--theme-border);
  display: flex;
  justify-content: space-around;
  align-items: center;
  z-index: 1000;
  padding-bottom: env(safe-area-inset-bottom);
}
.tab-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  color: var(--theme-text-muted);
  text-decoration: none;
  padding: 4px 12px;
  border-radius: 8px;
  transition: color 0.2s;
}
.tab-item.active {
  color: var(--theme-accent);
}
.tab-label {
  font-size: 10px;
  line-height: 1;
}
</style>
```

- [ ] **Step 2: 验证编译**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -10
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/MobileTabBar.vue
git commit -m "feat: add MobileTabBar component for touch device navigation"
```

---

### Task 1.2: MobileDrawer 组件

**Files:**
- Create: `frontend/src/components/MobileDrawer.vue`

- [ ] **Step 1: 创建 MobileDrawer.vue**

```vue
<template>
  <el-drawer
    v-model="visible"
    direction="ltr"
    size="220px"
    :with-header="false"
    :close-on-click-modal="true"
  >
    <div class="drawer-content">
      <div class="drawer-brand">AI Group RP</div>
      <el-menu :default-active="route.path" router @select="visible = false">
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
        <el-menu-item index="/settings/account">
          <el-icon><User /></el-icon>
          <template #title>个人设置</template>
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
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { House, ChatDotRound, Collection, Connection, Setting, User } from '@element-plus/icons-vue'

const route = useRoute()
const auth = useAuthStore()

const visible = defineModel<boolean>({ required: true })
</script>

<style scoped>
.drawer-content {
  padding: 16px 0;
}
.drawer-brand {
  padding: 0 16px 16px;
  font-size: 16px;
  font-weight: 700;
  color: var(--theme-text);
  border-bottom: 1px solid var(--theme-border);
  margin-bottom: 8px;
}
.drawer-content :deep(.el-menu) {
  border-right: none;
  background: transparent;
}
</style>
```

- [ ] **Step 2: 验证编译**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -10
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/MobileDrawer.vue
git commit -m "feat: add MobileDrawer component for narrow desktop navigation"
```

---

### Task 1.3: AppLayout 三模式切换

**Files:**
- Modify: `frontend/src/components/AppLayout.vue`

- [ ] **Step 1: 重写 AppLayout.vue**

将整个文件替换为：

```vue
<template>
  <!-- Desktop: sidebar -->
  <el-container v-if="navMode === 'sidebar'" class="h-screen">
    <el-aside :width="collapsed ? '48px' : '220px'" class="sidebar-container" :class="{ collapsed }">
      <div class="sidebar-header" :class="collapsed ? 'px-2 py-4' : 'px-4 py-4'">
        <span v-if="!collapsed" class="text-lg font-bold">AI Group RP</span>
        <span v-else class="text-lg font-bold text-center w-full block">AI</span>
      </div>
      <el-menu :default-active="$route.path" router :collapse="collapsed" :collapse-transition="true">
        <el-menu-item index="/"><el-icon><House /></el-icon><template #title>仪表盘</template></el-menu-item>
        <el-menu-item index="/rooms"><el-icon><ChatDotRound /></el-icon><template #title>房间管理</template></el-menu-item>
        <el-sub-menu index="library">
          <template #title><el-icon><Collection /></el-icon><span>角色库</span></template>
          <el-menu-item index="/library/characters">角色卡</el-menu-item>
          <el-menu-item index="/library/worldbooks">世界书</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/providers"><el-icon><Connection /></el-icon><template #title>提供商</template></el-menu-item>
        <el-sub-menu v-if="auth.isAdmin" index="admin">
          <template #title><el-icon><Setting /></el-icon><span>系统管理</span></template>
          <el-menu-item index="/admin/invites">邀请码</el-menu-item>
          <el-menu-item index="/admin/users">账号</el-menu-item>
        </el-sub-menu>
      </el-menu>
      <div class="sidebar-toggle" @click="toggleSidebar">
        <el-icon :size="16"><DArrowLeft v-if="!collapsed" /><DArrowRight v-else /></el-icon>
      </div>
    </el-aside>
    <el-container>
      <el-header class="header-bar">
        <span class="text-lg font-medium">{{ $route.meta.title || '' }}</span>
        <div class="flex items-center gap-3">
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
      <el-main class="main-content"><router-view /></el-main>
    </el-container>
  </el-container>

  <!-- Mobile tabbar mode (touch device) -->
  <div v-else-if="navMode === 'tabbar'" class="mobile-shell">
    <main class="mobile-main"><router-view /></main>
    <MobileTabBar />
  </div>

  <!-- Mobile drawer mode (narrow desktop, no touch) -->
  <div v-else class="mobile-shell">
    <header class="mobile-header">
      <el-button :icon="Menu" text @click="drawerOpen = true" />
      <span class="font-medium truncate">{{ $route.meta.title || 'AI Group RP' }}</span>
      <div class="flex items-center gap-2">
        <el-tooltip :content="theme === 'dark' ? '亮色' : '暗色'">
          <el-button :icon="theme === 'dark' ? Sunny : Moon" text size="small" @click="toggleTheme" />
        </el-tooltip>
        <el-dropdown @command="handleCommand">
          <span class="cursor-pointer text-sm">{{ auth.isAdmin ? '管理员' : '用户' }}</span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="account">个人设置</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>
    <main class="mobile-main"><router-view /></main>
    <MobileDrawer v-model="drawerOpen" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useTheme } from '../composables/useTheme'
import { useSidebar } from '../composables/useSidebar'
import { useResponsive } from '../composables/useResponsive'
import MobileTabBar from './MobileTabBar.vue'
import MobileDrawer from './MobileDrawer.vue'
import {
  House, ChatDotRound, Collection, Connection, Setting,
  DArrowLeft, DArrowRight, Sunny, Moon, Menu
} from '@element-plus/icons-vue'

const router = useRouter()
const auth = useAuthStore()
const { theme, toggleTheme } = useTheme()
const { collapsed, toggleSidebar } = useSidebar()
const { navMode } = useResponsive()
const drawerOpen = ref(false)

function handleCommand(cmd: string) {
  if (cmd === 'logout') { auth.logout(); router.push('/login') }
  else if (cmd === 'account') { router.push('/settings/account') }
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
.sidebar-container :deep(.el-menu--collapse) {
  --el-menu-base-level-padding: 12px;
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
.sidebar-toggle:hover { color: var(--theme-text); }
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

/* Mobile shell */
.mobile-shell {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  background: var(--theme-bg);
}
.mobile-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  height: 48px;
  background: var(--theme-header-bg);
  border-bottom: 1px solid var(--theme-border);
  color: var(--theme-text);
  flex-shrink: 0;
}
.mobile-main {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}
/* tabbar mode: leave room at bottom */
.mobile-shell .mobile-main {
  padding-bottom: 68px;
}
</style>
```

- [ ] **Step 2: 验证编译**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -20
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/AppLayout.vue
git commit -m "feat: add tri-mode responsive layout (sidebar/tabbar/drawer)"
```

---

### Task 1.4: 聊天页手机端简化 Header

**Files:**
- Modify: `frontend/src/views/ChatView.vue`

- [ ] **Step 1: 添加 import 和状态**

在 `<script setup>` 的 import 区域追加：

```typescript
import { useResponsive } from '../composables/useResponsive'
import { ArrowLeft, MoreFilled } from '@element-plus/icons-vue'
const { isMobile } = useResponsive()
```

在 `autoRelay` ref 附近追加：

```typescript
const showMoreMenu = ref(false)
```

- [ ] **Step 2: 替换 Header 区域**

将 template 中第 3-24 行的 header div 替换为：

```vue
    <!-- Desktop Header -->
    <div v-if="!isMobile" class="flex items-center justify-between mb-4">
      <h2 class="text-xl font-bold">{{ roomName }}</h2>
      <div class="flex gap-2 items-center">
        <el-select v-model="selectedProviderId" size="small" style="width: 140px" placeholder="选择服务商">
          <el-option v-for="p in allProviders" :key="p.id" :value="p.id" :label="p.name" />
        </el-select>
        <el-tooltip content="思维模式（需要推理模型支持）">
          <el-switch v-model="thinkingMode" active-text="思维" inactive-text="" size="small" />
        </el-tooltip>
        <el-select v-if="thinkingMode" v-model="thinkingLevel" size="small" style="width: 90px">
          <el-option v-for="opt in thinkingOptions" :key="opt.value" :value="opt.value" :label="opt.label" />
        </el-select>
        <el-button size="small" @click="$router.push(`/rooms/${roomId}/settings`)">设置</el-button>
        <el-tag :type="autoRelay ? 'success' : 'info'">{{ autoRelay ? '自动接力' : '手动模式' }}</el-tag>
      </div>
    </div>

    <!-- Mobile Header -->
    <div v-else class="mobile-chat-header">
      <el-button :icon="ArrowLeft" text @click="$router.push('/rooms')" />
      <span class="font-semibold truncate flex-1">{{ roomName }}</span>
      <el-popover v-model:visible="showMoreMenu" placement="bottom-end" :width="200" trigger="click">
        <template #reference>
          <el-button :icon="MoreFilled" text />
        </template>
        <div class="more-menu">
          <div class="more-menu-item">
            <span class="text-xs" style="color: var(--theme-text-muted)">服务商</span>
            <el-select v-model="selectedProviderId" size="small" style="width: 140px">
              <el-option v-for="p in allProviders" :key="p.id" :value="p.id" :label="p.name" />
            </el-select>
          </div>
          <div class="more-menu-item">
            <span class="text-xs" style="color: var(--theme-text-muted)">思维模式</span>
            <el-switch v-model="thinkingMode" size="small" />
          </div>
          <div class="more-menu-item" v-if="thinkingMode">
            <span class="text-xs" style="color: var(--theme-text-muted)">思维等级</span>
            <el-select v-model="thinkingLevel" size="small" style="width: 90px">
              <el-option v-for="opt in thinkingOptions" :key="opt.value" :value="opt.value" :label="opt.label" />
            </el-select>
          </div>
          <el-divider style="margin: 8px 0" />
          <el-button size="small" @click="$router.push(`/rooms/${roomId}/settings`); showMoreMenu = false">房间设置</el-button>
        </div>
      </el-popover>
    </div>
```

- [ ] **Step 3: 将根容器切换为动态高度**

将第 2 行：
```vue
  <div class="flex flex-col h-[calc(100vh-120px)]">
```
替换为：
```vue
  <div :class="isMobile ? 'mobile-chat-container' : 'flex flex-col h-[calc(100vh-120px)]'">
```

- [ ] **Step 4: 追加样式**

在 `<style scoped>` 末尾追加：

```css
.mobile-chat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.mobile-chat-container {
  display: flex;
  flex-direction: column;
  height: calc(100dvh - 104px);
}
.more-menu {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.more-menu-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
```

- [ ] **Step 5: 验证编译 + Commit**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -20
git add frontend/src/views/ChatView.vue
git commit -m "feat: add mobile simplified header with more-menu for chat view"
```

---

### Task 1.5: 表格页卡片列表 + 弹窗全屏 CSS

**Files:**
- Modify: `frontend/src/views/RoomsView.vue`
- Modify: `frontend/src/views/CharactersView.vue`
- Modify: `frontend/src/views/WorldBooksView.vue`
- Modify: `frontend/src/views/AdminInvitesView.vue`
- Modify: `frontend/src/views/AdminUsersView.vue`
- Modify: `frontend/src/style.css`

每个表格页面做相同的三步：import useResponsive、el-table 加 `v-if="!isMobile"`、追加卡片模板。

- [ ] **Step 1: RoomsView.vue — 添加卡片列表**

在 `<script setup>` 中添加：
```typescript
import { useResponsive } from '../composables/useResponsive'
const { isMobile } = useResponsive()
```

在 `<el-table v-if="!isMobile" ...>` 之后追加 v-else 卡片块：

```vue
<div v-else class="mobile-cards">
  <div v-for="room in rooms" :key="room.id" class="mobile-card">
    <div class="mobile-card-body">
      <span class="font-semibold">{{ room.name }}</span>
      <span class="text-xs" style="color: var(--theme-text-muted)">{{ room.created_at }}</span>
    </div>
    <div class="mobile-card-actions">
      <el-button size="small" @click="$router.push(`/rooms/${room.id}`)">进入</el-button>
      <el-button size="small" @click="$router.push(`/rooms/${room.id}/settings`)">设置</el-button>
      <el-button size="small" type="danger" @click="deleteRoom(room.id)">删除</el-button>
    </div>
  </div>
  <el-empty v-if="rooms.length === 0" description="暂无房间" />
</div>
```

在 `<style scoped>` 末尾追加：
```css
.mobile-cards { display: flex; flex-direction: column; gap: 8px; }
.mobile-card {
  background: var(--theme-card-bg);
  border: 1px solid var(--theme-border);
  border-radius: 8px;
  padding: 12px;
}
.mobile-card-body {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.mobile-card-actions {
  display: flex;
  gap: 8px;
}
```

- [ ] **Step 2: CharactersView.vue — 添加卡片列表**

同模式。卡片内容：
```vue
<div v-else class="mobile-cards">
  <div v-for="char in characters" :key="char.id" class="mobile-card">
    <div class="mobile-card-body">
      <div class="flex items-center gap-2">
        <div class="avatar-cell"><!-- 头像逻辑同 el-table 的头像列 --></div>
        <div>
          <span class="font-semibold">{{ char.name }}</span>
          <span class="text-xs block" style="color: var(--theme-text-muted)">{{ char.model || '跟随房间默认' }}</span>
        </div>
      </div>
    </div>
    <div class="mobile-card-actions">
      <el-button size="small" @click="openEdit(char)">编辑</el-button>
      <el-button size="small" type="danger" @click="deleteCharacter(char)">删除</el-button>
    </div>
  </div>
  <el-empty v-if="characters.length === 0" description="暂无角色卡" />
</div>
```

+ 同款 `.mobile-card*` 样式。

- [ ] **Step 3: WorldBooksView.vue — 添加卡片列表**

卡片内容：
```vue
<div v-else class="mobile-cards">
  <div v-for="book in books" :key="book.id" class="mobile-card">
    <div class="mobile-card-body">
      <span class="font-semibold">{{ book.name }}</span>
      <span class="text-xs" style="color: var(--theme-text-muted)">{{ book.entry_count ?? 0 }} 条目</span>
    </div>
    <div class="mobile-card-actions">
      <el-button size="small" @click="openBook(book.id)">编辑</el-button>
      <el-button size="small" @click="exportBook(book.id)">导出</el-button>
      <el-button size="small" type="danger" @click="deleteBook(book)">删除</el-button>
    </div>
  </div>
  <el-empty v-if="books.length === 0" description="暂无世界书" />
</div>
```

+ 同款 `.mobile-card*` 样式。

- [ ] **Step 4: AdminInvitesView.vue — 添加卡片列表**

卡片内容：
```vue
<div v-else class="mobile-cards">
  <div v-for="inv in invites" :key="inv.id" class="mobile-card">
    <div class="mobile-card-body">
      <code class="font-semibold">{{ inv.code }}</code>
      <el-tag :type="inv.is_used ? 'info' : 'success'" size="small">{{ inv.is_used ? '已用' : '可用' }}</el-tag>
    </div>
    <div class="text-xs" style="color: var(--theme-text-muted)">过期: {{ inv.expires_at }}</div>
  </div>
  <el-empty v-if="invites.length === 0" description="暂无邀请码" />
</div>
```

+ 同款 `.mobile-card*` 样式。

- [ ] **Step 5: AdminUsersView.vue — 添加卡片列表**

卡片内容：
```vue
<div v-else class="mobile-cards">
  <div v-for="u in users" :key="u.id" class="mobile-card">
    <div class="mobile-card-body">
      <span class="font-semibold">{{ u.username }}</span>
      <el-tag :type="u.role === 'admin' ? 'danger' : 'info'" size="small">{{ u.role }}</el-tag>
    </div>
    <div class="mobile-card-actions">
      <el-button size="small" @click="generateRecovery(u.id)">恢复密钥</el-button>
    </div>
  </div>
  <el-empty v-if="users.length === 0" description="暂无用户" />
</div>
```

+ 同款 `.mobile-card*` 样式。

- [ ] **Step 6: style.css — 全局 Dialog 全屏 + 表格溢出**

在 `frontend/src/style.css` 末尾追加：

```css
/* ===== Mobile: fullscreen dialogs ===== */
@media (max-width: 768px) {
  .el-dialog {
    width: 100% !important;
    max-width: 100vw !important;
    margin: 0 !important;
    border-radius: 0 !important;
    height: 100dvh !important;
    max-height: 100dvh !important;
    display: flex !important;
    flex-direction: column !important;
  }
  .el-dialog__header { flex-shrink: 0; }
  .el-dialog__body { flex: 1; overflow-y: auto; }
  .el-dialog__footer { flex-shrink: 0; }
  .el-table { overflow-x: auto; }
}
```

- [ ] **Step 7: 验证编译 + Commit**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -20
git add frontend/src/views/RoomsView.vue frontend/src/views/CharactersView.vue frontend/src/views/WorldBooksView.vue frontend/src/views/AdminInvitesView.vue frontend/src/views/AdminUsersView.vue frontend/src/style.css
git commit -m "feat: add responsive card lists for table pages + mobile fullscreen dialogs"
```

---

### Task 1.6: Docker 构建 + 手机端验证

- [ ] **Step 1: 构建**

```bash
cd frontend && npm run build
cd .. && docker compose build --no-cache && docker compose up -d
```

- [ ] **Step 2: 手机端验证**

Chrome DevTools 设备模拟 (375px / 768px)：
1. 底部 TabBar 在触摸模式出现
2. 汉堡菜单在非触摸窄屏出现
3. 表格页切卡片列表
4. 聊天页 header 简化、`…` 菜单可用
5. 弹窗全屏

- [ ] **Step 3: Commit (如有 fixup)**

```bash
git add -A && git commit -m "fix: mobile UI adjustments after testing"
```

---

## 功能 2：前后端解耦 + 热更新

### Task 2.1: 后端 model + 热更新端点

**Files:**
- Modify: `backend/app/models.py`
- Modify: `backend/app/routers/debug.py`

- [ ] **Step 1: 新增 Pydantic model**

在 `backend/app/models.py` 末尾追加：

```python
# Frontend deploy
class FrontendStatusResponse(BaseModel):
    file_count: int
    total_size_mb: float
    last_modified: Optional[str] = None
    files: list[str] = []
```

- [ ] **Step 2: 更新 debug.py import**

在 `backend/app/routers/debug.py` 顶部 import 区追加：

```python
import os
import tarfile
import shutil
import tempfile
from pathlib import Path
from fastapi import UploadFile, File, Query, Request as FastAPIRequest
from fastapi.responses import PlainTextResponse
from app.models import FrontendStatusResponse
from datetime import datetime, timezone
```

- [ ] **Step 3: 在 debug.py 文件末尾追加端点**

在 `_handle_command` 函数之后追加：

```python
# --- Frontend deploy helpers ---

def _get_frontend_dist() -> Path:
    override = os.environ.get("FRONTEND_DIST")
    if override:
        return Path(override)
    return Path(__file__).parent.parent / "frontend" / "dist"


def _validate_dist_path(dist_dir: Path, subpath: str) -> Path:
    resolved = (dist_dir / subpath).resolve()
    if not str(resolved).startswith(str(dist_dir.resolve())):
        raise HTTPException(400, "Path traversal denied")
    if ".." in subpath.replace("\\", "/").split("/"):
        raise HTTPException(400, "Path traversal denied")
    return resolved


# --- Endpoints ---

@router.get("/frontend/status")
async def frontend_status(admin: dict = Depends(require_admin_elevated)):
    dist_dir = _get_frontend_dist()
    if not dist_dir.exists():
        return FrontendStatusResponse(file_count=0, total_size_mb=0, files=[])

    files = []
    total_size = 0
    newest_mtime = 0
    for f in sorted(dist_dir.rglob("*")):
        if f.is_file():
            rel = str(f.relative_to(dist_dir)).replace("\\", "/")
            files.append(rel)
            st = f.stat()
            total_size += st.st_size
            if st.st_mtime > newest_mtime:
                newest_mtime = st.st_mtime

    last_modified = datetime.fromtimestamp(newest_mtime, tz=timezone.utc).isoformat() if files else None

    logger.warning("Admin %s checking frontend status: %d files, %.2f MB", admin.get("id"), len(files), total_size / 1e6)

    return FrontendStatusResponse(
        file_count=len(files),
        total_size_mb=round(total_size / 1e6, 2),
        last_modified=last_modified,
        files=files,
    )


@router.put("/frontend/file")
async def frontend_put_file(
    request: FastAPIRequest,
    path: str = Query(..., description="Relative path within frontend/dist"),
    admin: dict = Depends(require_admin_elevated),
):
    dist_dir = _get_frontend_dist()
    target = _validate_dist_path(dist_dir, path)
    target.parent.mkdir(parents=True, exist_ok=True)

    body = await request.body()
    if len(body) > 10 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 10 MB)")

    target.write_bytes(body)
    logger.warning("Admin %s uploaded frontend file %s (%d bytes)", admin.get("id"), path, len(body))

    return {"ok": True, "path": path, "size": len(body)}


@router.put("/frontend/upload")
async def frontend_upload(
    file: UploadFile = File(...),
    admin: dict = Depends(require_admin_elevated),
):
    if not file.filename or not file.filename.endswith((".tar.gz", ".tgz")):
        raise HTTPException(400, "Expected .tar.gz or .tgz file")

    dist_dir = _get_frontend_dist()
    bak_dir = dist_dir.parent / "dist.bak"

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(400, "Archive too large (max 50 MB)")

    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        with tarfile.open(tmp_path, "r:gz") as tar:
            file_count = 0
            for member in tar.getmembers():
                if member.name.startswith("/") or ".." in member.name:
                    raise HTTPException(400, f"Unsafe path in archive: {member.name}")
                file_count += 1
                if file_count > 200:
                    raise HTTPException(400, "Too many files in archive (max 200)")

            if dist_dir.exists():
                if bak_dir.exists():
                    shutil.rmtree(bak_dir)
                shutil.move(str(dist_dir), str(bak_dir))

            dist_dir.mkdir(parents=True, exist_ok=True)
            tar.extractall(str(dist_dir))

        if not (dist_dir / "index.html").exists():
            if bak_dir.exists():
                if dist_dir.exists():
                    shutil.rmtree(str(dist_dir))
                shutil.move(str(bak_dir), str(dist_dir))
            raise HTTPException(400, "Archive must contain index.html at root")

        logger.warning("Admin %s deployed frontend: %d files (%.1f MB)", admin.get("id"), file_count, len(content) / 1e6)

        return {"ok": True, "file_count": file_count, "size_mb": round(len(content) / 1e6, 2)}

    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
```

- [ ] **Step 4: 验证编译 + Commit**

```bash
cd backend && python -c "import py_compile; py_compile.compile('app/routers/debug.py', doraise=True); py_compile.compile('app/models.py', doraise=True); print('OK')"
git add backend/app/routers/debug.py backend/app/models.py
git commit -m "feat: add frontend hot-deploy endpoints (status/upload/single-file)"
```

---

### Task 2.2: 前端部署 CLI 工具

**Files:**
- Create: `tools/frontend_deploy.py`

- [ ] **Step 1: 创建 frontend_deploy.py**

```python
#!/usr/bin/env python3
"""Frontend hot-deploy CLI — uses SSH key auth to push frontend to server.

Usage:
  python frontend_deploy.py status                 # Check server frontend
  python frontend_deploy.py put <path>              # Upload single file
  python frontend_deploy.py deploy --dist <dir>     # Full tar.gz deploy
"""
import argparse
import base64
import hashlib
import json
import logging
import os
import ssl
import sys
import tarfile
import urllib.request
import urllib.error
from getpass import getpass
from pathlib import Path
from io import BytesIO

from cryptography.hazmat.primitives.serialization import load_ssh_private_key

logging.basicConfig(format="%(levelname)s: %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def get_server() -> str:
    return os.environ.get("SSH_SERVER", "https://chat.example.com").rstrip("/")


def get_key_path() -> str:
    return os.environ.get("SSH_KEY_PATH", str(Path.home() / ".ssh" / "id_ed25519"))


def get_fingerprint(pub_key_path: str) -> str:
    pub_path = pub_key_path + ".pub"
    with open(pub_path, "r") as f:
        key_content = f.read().strip()
    parts = key_content.split()
    raw = base64.b64decode(parts[1])
    digest = hashlib.sha256(raw).digest()
    b64 = base64.b64encode(digest).rstrip(b"=").decode()
    return f"SHA256:{b64}"


def api_request(path: str, data=None, token=None, method="GET", body_bytes=None, content_type=None):
    server = get_server()
    url = f"{server}{path}"
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type

    if body_bytes:
        body = body_bytes
    elif data is not None:
        body = json.dumps(data).encode()
    else:
        body = None

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    ctx = ssl.create_default_context()
    try:
        resp = urllib.request.urlopen(req, context=ctx)
        content = resp.read()
        ct = resp.headers.get("Content-Type", "")
        if "application/json" in ct:
            return json.loads(content)
        return content
    except urllib.error.HTTPError as e:
        err_body = e.read().decode(errors="ignore")
        logger.error("HTTP %d: %s", e.code, err_body[:200])
        sys.exit(1)


def do_ssh_auth() -> str:
    key_path = get_key_path()
    fingerprint = get_fingerprint(key_path)

    resp = api_request("/api/auth/ssh/challenge", {"fingerprint": fingerprint})
    challenge_bytes = base64.b64decode(resp["challenge"])

    password = os.environ.get("SSH_KEY_PASSWORD", "").encode()
    with open(key_path, "rb") as f:
        key_data = f.read()
    try:
        private_key = load_ssh_private_key(key_data, password=password)
    except Exception:
        if password:
            raise
        try:
            pwd = getpass(f"SSH key passphrase ({key_path}): ")
            private_key = load_ssh_private_key(key_data, password=pwd.encode())
        except Exception:
            logger.error("Could not load private key. Set SSH_KEY_PASSWORD env var if encrypted.")
            raise

    signature = private_key.sign(challenge_bytes)
    sig_b64 = base64.b64encode(signature).decode()
    resp = api_request("/api/auth/ssh/verify", {"fingerprint": fingerprint, "signature": sig_b64})
    return resp["token"]


def cmd_status(token: str):
    result = api_request("/api/debug/frontend/status", token=token)
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_put(token: str, filepath: str):
    local = Path(filepath)
    if not local.exists():
        logger.error("File not found: %s", filepath)
        sys.exit(1)

    data = local.read_bytes()
    path_param = filepath.replace("\\", "/")

    from urllib.parse import quote
    url_path = f"/api/debug/frontend/file?path={quote(path_param)}"

    server = get_server()
    url = f"{server}{url_path}"
    req = urllib.request.Request(url, data=data, method="PUT")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/octet-stream")

    ctx = ssl.create_default_context()
    try:
        resp = urllib.request.urlopen(req, context=ctx)
        result = json.loads(resp.read())
        logger.info("Uploaded: %s (%d bytes)", result["path"], result["size"])
    except urllib.error.HTTPError as e:
        err_body = e.read().decode(errors="ignore")
        logger.error("HTTP %d: %s", e.code, err_body[:300])
        sys.exit(1)


def cmd_deploy(token: str, dist_dir: str):
    dist = Path(dist_dir)
    if not dist.exists() or not (dist / "index.html").exists():
        logger.error("dist dir must contain index.html: %s", dist)
        sys.exit(1)

    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for f in sorted(dist.rglob("*")):
            if f.is_file():
                arcname = str(f.relative_to(dist)).replace("\\", "/")
                tar.add(str(f), arcname=arcname)
    data = buf.getvalue()

    server = get_server()
    url = f"{server}/api/debug/frontend/upload"
    boundary = "----DeployBoundary"

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="frontend.tar.gz"\r\n'
        f"Content-Type: application/gzip\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()

    req = urllib.request.Request(url, data=body, method="PUT")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

    ctx = ssl.create_default_context()
    try:
        resp = urllib.request.urlopen(req, context=ctx)
        result = json.loads(resp.read())
        logger.info("Deployed: %d files (%.1f MB)", result["file_count"], result["size_mb"])
    except urllib.error.HTTPError as e:
        err_body = e.read().decode(errors="ignore")
        logger.error("HTTP %d: %s", e.code, err_body[:300])
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Frontend hot-deploy CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show server frontend status")

    put_p = sub.add_parser("put", help="Upload a single file")
    put_p.add_argument("path", help="Local file path (relative to dist)")

    deploy_p = sub.add_parser("deploy", help="Deploy full frontend dist")
    deploy_p.add_argument("--dist", required=True, help="Path to frontend/dist directory")

    parser.add_argument("--token", "-t", help="Use existing elevated JWT")
    args = parser.parse_args()

    if args.token:
        token = args.token
    else:
        logger.info("Authenticating with SSH key: %s", get_key_path())
        try:
            token = do_ssh_auth()
        except Exception as e:
            logger.error("Auth failed: %s", e)
            sys.exit(1)
        logger.info("Authenticated (elevated admin)")

    if args.cmd == "status":
        cmd_status(token)
    elif args.cmd == "put":
        cmd_put(token, args.path)
    elif args.cmd == "deploy":
        cmd_deploy(token, args.dist)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 验证语法 + Commit**

```bash
python -c "import py_compile; py_compile.compile('tools/frontend_deploy.py', doraise=True); print('OK')"
git add tools/frontend_deploy.py
git commit -m "feat: add frontend_deploy.py CLI for hot-deploy via SSH auth"
```

---

## 功能 3：供应商窗口结构优化

### Task 3.1: 后端模型代理端点

**Files:**
- Modify: `backend/app/models.py`
- Modify: `backend/app/routers/providers.py`

- [ ] **Step 1: 新增 ModelFetchRequest schema**

在 `backend/app/models.py` 末尾追加：

```python
# Provider model fetch
class ModelFetchRequest(BaseModel):
    base_url: str
    api_key: str
```

- [ ] **Step 2: 重写 providers.py**

将 `backend/app/routers/providers.py` 替换为：

```python
"""Provider listing and model auto-discovery."""
import json
import logging
from fastapi import APIRouter, HTTPException
from app.config import settings
from app.models import ModelFetchRequest
import httpx

logger = logging.getLogger("uvicorn.error")
router = APIRouter()


@router.get("")
async def list_providers():
    with open(settings.providers_config, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@router.post("/models")
async def fetch_models(req: ModelFetchRequest):
    """Proxy GET /models to provider API. Returns filtered chat model IDs."""
    base_url = req.base_url.rstrip("/")
    models_url = f"{base_url}/models"

    headers = {
        "Authorization": f"Bearer {req.api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(models_url, headers=headers)
    except httpx.TimeoutException:
        raise HTTPException(502, "Provider /models request timed out")
    except httpx.RequestError as e:
        raise HTTPException(502, f"Cannot reach provider: {e}")

    if resp.status_code != 200:
        raise HTTPException(
            resp.status_code if resp.status_code < 500 else 502,
            f"Provider returned {resp.status_code}: {resp.text[:200]}"
        )

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(502, "Provider returned non-JSON response")

    raw_models = data.get("data", data.get("models", []))
    if isinstance(raw_models, list):
        if raw_models and isinstance(raw_models[0], dict):
            all_ids = [m.get("id", "") for m in raw_models]
        else:
            all_ids = [str(m) for m in raw_models]
    else:
        all_ids = []

    SKIP_PREFIXES = (
        "text-embedding", "text-moderation", "whisper-", "tts-",
        "dall-e", "davinci", "babbage", "text-similarity",
    )
    SKIP_CONTAINS = ("embedding", "moderation", "audio", "whisper", "tts", "dall-e", "transcription")

    chat_models = []
    for mid in all_ids:
        if not mid:
            continue
        lower = mid.lower()
        if lower.startswith(SKIP_PREFIXES):
            continue
        if any(kw in lower for kw in SKIP_CONTAINS):
            continue
        chat_models.append(mid)

    logger.info("Model fetch from %s: %d total → %d chat models", base_url, len(all_ids), len(chat_models))
    return {"models": chat_models}
```

- [ ] **Step 3: 验证编译 + Commit**

```bash
cd backend && python -c "import py_compile; py_compile.compile('app/routers/providers.py', doraise=True); py_compile.compile('app/models.py', doraise=True); print('OK')"
git add backend/app/routers/providers.py backend/app/models.py
git commit -m "feat: add POST /api/providers/models proxy endpoint for model auto-discovery"
```

---

### Task 3.2: ProviderDetail 组件

**Files:**
- Create: `frontend/src/components/ProviderDetail.vue`

- [ ] **Step 1: 创建 ProviderDetail.vue**

```vue
<template>
  <div class="provider-detail" v-if="provider">
    <div class="detail-section">
      <label class="detail-label">{{ provider.id.startsWith('custom-') ? '名称' : '服务商' }}</label>
      <el-input v-if="provider.id.startsWith('custom-')" v-model="localName" />
      <h3 v-else class="text-lg font-bold">{{ provider.name }} <el-tag size="small" type="primary">预设</el-tag></h3>
    </div>

    <div class="detail-section">
      <label class="detail-label">Base URL</label>
      <el-input v-model="localBaseUrl" />
    </div>

    <div class="detail-section">
      <label class="detail-label">API Key</label>
      <el-input v-model="localApiKey" type="password" show-password placeholder="sk-..." />
      <el-button type="primary" size="small" class="mt-2" :loading="saving" @click="$emit('save', localApiKey)">
        保存 API Key
      </el-button>
    </div>

    <div class="detail-section">
      <div class="flex items-center justify-between mb-2">
        <label class="detail-label">模型列表</label>
        <el-button size="small" :loading="fetchingModels" @click="fetchModels">
          🔄 从 API 获取
        </el-button>
      </div>

      <div v-if="modelFetchError" class="text-xs mb-2" style="color: var(--theme-danger)">
        {{ modelFetchError }}
      </div>

      <div class="model-list">
        <el-checkbox
          v-for="m in mergedModels"
          :key="m.id"
          v-model="selectedModels"
          :label="m.id"
          :value="m.id"
          size="small"
        >
          <span>{{ m.id }}</span>
          <el-tag size="small" :type="m.source === 'api' ? 'success' : 'info'" class="ml-1">
            {{ m.source === 'api' ? 'API' : '手动' }}
          </el-tag>
        </el-checkbox>
      </div>

      <div class="flex gap-2 mt-2">
        <el-input v-model="newModelId" size="small" placeholder="手动添加模型 ID" @keydown.enter="addManualModel" />
        <el-button size="small" @click="addManualModel" :disabled="!newModelId.trim()">添加</el-button>
      </div>
    </div>

    <div class="detail-section" v-if="provider.id.startsWith('custom-')">
      <el-button type="danger" @click="$emit('delete')">删除此服务商</el-button>
    </div>
  </div>
  <div v-else class="provider-empty">
    <el-empty description="选择一个服务商" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useApi } from '../composables/useApi'

interface Provider {
  id: string
  name: string
  base_url: string
  models: any[]
  type?: 'predefined' | 'custom'
}

const props = defineProps<{
  provider: Provider | null
  apiKey: string
}>()

const emit = defineEmits<{
  save: [apiKey: string]
  delete: []
  'update:models': [models: string[]]
}>()

const { request } = useApi()

const localName = ref('')
const localBaseUrl = ref('')
const localApiKey = ref('')
const saving = ref(false)
const fetchingModels = ref(false)
const modelFetchError = ref('')
const apiModels = ref<string[]>([])
const manualModels = ref<string[]>([])
const newModelId = ref('')

watch(() => props.provider, (p) => {
  if (p) {
    localName.value = p.name
    localBaseUrl.value = p.base_url
    localApiKey.value = props.apiKey || ''
    apiModels.value = []
    manualModels.value = (p.models || []).map((m: any) => typeof m === 'string' ? m : m.id || m.name || '').filter(Boolean)
    newModelId.value = ''
    modelFetchError.value = ''
  }
}, { immediate: true })

const mergedModels = computed(() => {
  const seen = new Set<string>()
  const result: { id: string; source: 'api' | 'manual' }[] = []
  for (const id of apiModels.value) {
    if (!seen.has(id)) { seen.add(id); result.push({ id, source: 'api' }) }
  }
  for (const id of manualModels.value) {
    if (!seen.has(id)) { seen.add(id); result.push({ id, source: 'manual' }) }
  }
  return result
})

const selectedModels = computed({
  get: () => manualModels.value.filter(m => m),
  set: (vals: string[]) => {
    manualModels.value = vals
    emit('update:models', vals)
  },
})

function addManualModel() {
  const id = newModelId.value.trim()
  if (!id) return
  if (!manualModels.value.includes(id)) {
    manualModels.value.push(id)
  }
  newModelId.value = ''
  emit('update:models', [...manualModels.value])
}

async function fetchModels() {
  if (!localBaseUrl.value || !localApiKey.value) {
    modelFetchError.value = '请先填写 Base URL 和 API Key'
    return
  }
  fetchingModels.value = true
  modelFetchError.value = ''
  try {
    const resp = await request('/providers/models', {
      method: 'POST',
      body: JSON.stringify({ base_url: localBaseUrl.value, api_key: localApiKey.value }),
    })
    apiModels.value = resp.models || []

    // Auto-select new API models
    const current = new Set(manualModels.value)
    for (const m of apiModels.value) {
      if (!current.has(m)) manualModels.value.push(m)
    }
    emit('update:models', [...manualModels.value])
    ElMessage.success(`获取到 ${apiModels.value.length} 个模型`)
  } catch (e: any) {
    modelFetchError.value = e.message || '获取失败'
  } finally {
    fetchingModels.value = false
  }
}
</script>

<style scoped>
.provider-detail { padding: 8px; }
.detail-section { margin-bottom: 20px; }
.detail-label {
  display: block;
  font-size: 12px;
  color: var(--theme-text-muted);
  margin-bottom: 4px;
}
.model-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 240px;
  overflow-y: auto;
  padding: 8px;
  background: var(--theme-input-bg);
  border: 1px solid var(--theme-border);
  border-radius: 6px;
}
.provider-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}
</style>
```

- [ ] **Step 2: 验证编译 + Commit**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -10
git add frontend/src/components/ProviderDetail.vue
git commit -m "feat: add ProviderDetail component for model editing and auto-discovery"
```

---

### Task 3.3: 重写 ProvidersView 为左右分栏

**Files:**
- Modify: `frontend/src/views/ProvidersView.vue` — 完全重写

- [ ] **Step 1: 重写 ProvidersView.vue**

将整个文件替换为：

```vue
<template>
  <div class="providers-layout">
    <!-- Left: provider list -->
    <aside class="provider-list-panel">
      <div class="panel-header">
        <el-input v-model="searchText" size="small" placeholder="搜索服务商..." clearable />
        <el-button type="primary" size="small" @click="openAddDialog">添加</el-button>
      </div>
      <div class="provider-nav">
        <div
          v-for="p in filteredPreset"
          :key="p.id"
          class="provider-nav-item"
          :class="{ active: selectedId === p.id }"
          @click="selectProvider(p.id)"
        >
          <span>{{ p.name }}</span>
          <el-tag size="small" type="primary">预设</el-tag>
        </div>
        <div v-if="filteredCustom.length > 0" class="nav-divider">
          <span class="text-xs" style="color: var(--theme-text-muted)">自定义</span>
        </div>
        <div
          v-for="p in filteredCustom"
          :key="p.id"
          class="provider-nav-item"
          :class="{ active: selectedId === p.id }"
          @click="selectProvider(p.id)"
        >
          <span>{{ p.name }}</span>
        </div>
        <el-empty v-if="filteredPreset.length === 0 && filteredCustom.length === 0" description="无匹配服务商" />
      </div>
    </aside>

    <!-- Right: detail -->
    <main class="provider-detail-panel">
      <ProviderDetail
        :provider="selectedProvider"
        :api-key="selectedApiKey"
        @save="saveApiKey"
        @delete="deleteProvider"
        @update:models="onModelsUpdated"
      />
    </main>

    <!-- Add custom provider dialog -->
    <el-dialog v-model="dialogVisible" title="添加自定义服务商" :fullscreen="isMobile">
      <el-form label-width="80px">
        <el-form-item label="名称">
          <el-input v-model="dialogForm.name" placeholder="如：我的 OpenAI" />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="dialogForm.base_url" placeholder="https://api.openai.com/v1" />
        </el-form-item>
        <el-form-item label="模型">
          <div class="w-full">
            <div v-for="(_, idx) in dialogForm.models" :key="idx" class="flex gap-2 mb-2">
              <el-input v-model="dialogForm.models[idx]" placeholder="模型 ID" size="small" class="flex-1" />
              <el-button size="small" type="danger" link @click="dialogForm.models.splice(idx, 1)">移除</el-button>
            </div>
            <el-button size="small" @click="dialogForm.models.push('')">添加模型</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveCustomProvider">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useResponsive } from '../composables/useResponsive'
import { ElMessage, ElMessageBox } from 'element-plus'
import ProviderDetail from '../components/ProviderDetail.vue'

interface ProviderData {
  id: string
  name: string
  base_url: string
  models: any[]
  type?: 'predefined' | 'custom'
}

const { request } = useApi()
const crypto = useCryptoStore()
const { isMobile } = useResponsive()

const presetProviders = ref<ProviderData[]>([])
const customProviders = ref<ProviderData[]>([])
const apiKeys = reactive<Record<string, string>>({})
const selectedId = ref<string | null>(null)
const searchText = ref('')

// Dialog
const dialogVisible = ref(false)
const dialogForm = reactive({ name: '', base_url: '', models: [''] })

const filteredPreset = computed(() =>
  presetProviders.value.filter(p => !searchText.value || p.name.includes(searchText.value))
)
const filteredCustom = computed(() =>
  customProviders.value.filter(p => !searchText.value || p.name.includes(searchText.value))
)

const selectedProvider = computed<ProviderData | null>(() => {
  if (!selectedId.value) return null
  return [...presetProviders.value, ...customProviders.value].find(p => p.id === selectedId.value) || null
})

const selectedApiKey = computed(() => apiKeys[selectedId.value || ''] || '')

onMounted(async () => {
  try {
    const [provRes, blob] = await Promise.all([request('/providers'), crypto.tryRestore()])
    presetProviders.value = (provRes.providers || []).map((p: any) => ({ ...p, type: 'predefined' }))
    if (blob?.api_keys) {
      for (const [id, key] of Object.entries(blob.api_keys as Record<string, string>)) {
        apiKeys[id] = key
      }
    }
    if (blob?.custom_providers) {
      customProviders.value = (blob.custom_providers as any[]).map((p: any) => ({ ...p, type: 'custom' }))
    }
    if (presetProviders.value.length > 0) selectedId.value = presetProviders.value[0].id
  } catch (e: any) {
    ElMessage.error('加载失败: ' + e.message)
  }
})

function selectProvider(id: string) { selectedId.value = id }

async function saveApiKey(apiKey: string) {
  if (!selectedId.value) return
  try {
    const blob = await crypto.tryRestore()
    if (!blob) { ElMessage.error('无法读取加密数据'); return }
    const updatedBlob = { ...blob, api_keys: { ...(blob.api_keys ?? {}), [selectedId.value]: apiKey } }
    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) { ElMessage.error('salt 丢失'); return }
    await request('/users/me/blob', { method: 'PUT', body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }) })
    apiKeys[selectedId.value] = apiKey
    ElMessage.success('API Key 已保存')
  } catch (e: any) {
    ElMessage.error('保存失败: ' + e.message)
  }
}

async function deleteProvider() {
  if (!selectedId.value) return
  try { await ElMessageBox.confirm('确定删除此服务商？', '确认') } catch { return }
  customProviders.value = customProviders.value.filter(p => p.id !== selectedId.value)
  delete apiKeys[selectedId.value]
  selectedId.value = presetProviders.value[0]?.id || customProviders.value[0]?.id || null
  await persistCustomProviders()
}

function onModelsUpdated(models: string[]) {
  if (!selectedProvider.value || selectedProvider.value.type !== 'custom') return
  const idx = customProviders.value.findIndex(p => p.id === selectedProvider.value!.id)
  if (idx >= 0) customProviders.value[idx].models = models
  persistCustomProviders()
}

function openAddDialog() {
  dialogForm.name = ''; dialogForm.base_url = ''; dialogForm.models = ['']
  dialogVisible.value = true
}

function saveCustomProvider() {
  if (!dialogForm.name.trim()) { ElMessage.warning('请输入名称'); return }
  if (!dialogForm.base_url.trim()) { ElMessage.warning('请输入 Base URL'); return }
  const validModels = dialogForm.models.filter(m => m.trim())
  if (validModels.length === 0) { ElMessage.warning('至少添加一个模型'); return }

  const id = 'custom-' + Date.now()
  customProviders.value.push({
    id, name: dialogForm.name.trim(), base_url: dialogForm.base_url.trim(),
    models: validModels, type: 'custom',
  })
  selectedId.value = id
  dialogVisible.value = false
  persistCustomProviders()
}

async function persistCustomProviders() {
  try {
    const blob = await crypto.tryRestore()
    if (!blob) return
    const updatedBlob = { ...blob, custom_providers: customProviders.value }
    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) return
    await request('/users/me/blob', { method: 'PUT', body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }) })
  } catch {}
}
</script>

<style scoped>
.providers-layout {
  display: flex;
  height: calc(100vh - 136px);
}
.provider-list-panel {
  width: 260px;
  flex-shrink: 0;
  border-right: 1px solid var(--theme-border);
  display: flex;
  flex-direction: column;
  background: var(--theme-card-bg);
}
.panel-header {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-bottom: 1px solid var(--theme-border);
}
.provider-nav { flex: 1; overflow-y: auto; }
.provider-nav-item {
  padding: 10px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  font-size: 13px;
  color: var(--theme-text);
  border-bottom: 1px solid var(--theme-border);
  transition: background 0.15s;
}
.provider-nav-item:hover { background: var(--theme-surface-hover); }
.provider-nav-item.active {
  background: var(--theme-surface-hover);
  border-left: 3px solid var(--theme-accent);
}
.nav-divider { padding: 8px 16px 4px; }
.provider-detail-panel { flex: 1; overflow-y: auto; }

@media (max-width: 768px) {
  .providers-layout { flex-direction: column; height: auto; }
  .provider-list-panel { width: 100%; max-height: 40vh; flex-shrink: 0; }
  .provider-detail-panel { flex: none; }
}
</style>
```

- [ ] **Step 2: 验证编译 + Commit**

```bash
cd frontend && npx vue-tsc --noEmit 2>&1 | head -20
git add frontend/src/views/ProvidersView.vue
git commit -m "feat: rewrite ProvidersView as left-right split with model auto-discovery"
```

---

### Task 3.4: Docker 构建 + 验证

- [ ] **Step 1: 构建**

```bash
cd frontend && npm run build
cd .. && docker compose build --no-cache && docker compose up -d
```

- [ ] **Step 2: 验证**

1. `/providers` — 左右分栏布局正常
2. 左侧选择服务商 → 右侧显示详情
3. 输入 API Key + 点击「从 API 获取」→ 模型加载
4. 添加自定义服务商 → 出现在列表 → 可编辑/删除
5. 手机模式：列表 → 详情切换正常

- [ ] **Step 3: Commit (如有 fixup)**

```bash
git add -A && git commit -m "fix: provider split-layout adjustments after testing"
```

---

## 提交序列总览

```
1.  feat: add useResponsive composable for mobile detection
2.  feat: add MobileTabBar component for touch device navigation
3.  feat: add MobileDrawer component for narrow desktop navigation
4.  feat: add tri-mode responsive layout (sidebar/tabbar/drawer)
5.  feat: add mobile simplified header with more-menu for chat view
6.  feat: add responsive card lists for table pages + mobile fullscreen dialogs
7.  fix: mobile UI adjustments after testing
8.  feat: add frontend hot-deploy endpoints (status/upload/single-file)
9.  feat: add frontend_deploy.py CLI for hot-deploy via SSH auth
10. feat: add POST /api/providers/models proxy endpoint for model auto-discovery
11. feat: add ProviderDetail component for model editing and auto-discovery
12. feat: rewrite ProvidersView as left-right split with model auto-discovery
13. fix: provider split-layout adjustments after testing
```
