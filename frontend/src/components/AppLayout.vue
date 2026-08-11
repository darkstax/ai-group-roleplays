<template>
  <!-- ========== Desktop Sidebar Mode ========== -->
  <el-container v-if="navMode === 'sidebar'" class="h-screen">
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

  <!-- ========== Mobile TabBar Mode (touch devices) ========== -->
  <div v-else-if="navMode === 'tabbar'" class="mobile-shell">
    <main class="mobile-main">
      <router-view />
    </main>
    <MobileTabBar />
  </div>

  <!-- ========== Mobile Drawer Mode (narrow desktop, no touch) ========== -->
  <div v-else-if="navMode === 'drawer'" class="mobile-shell">
    <header class="mobile-header">
      <el-button :icon="Menu" text @click="drawerOpen = true" />
      <span class="text-sm font-medium flex-1">{{ $route.meta.title || 'AI Group RP' }}</span>
      <el-tooltip :content="theme === 'dark' ? '切换到亮色模式' : '切换到暗色模式'">
        <el-button :icon="theme === 'dark' ? Sunny : Moon" circle size="small" text @click="toggleTheme" />
      </el-tooltip>
      <el-dropdown @command="handleCommand">
        <span class="cursor-pointer text-sm">{{ auth.isAdmin ? '管理员' : '用户' }} ▼</span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="account">个人设置</el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </header>
    <main class="mobile-main">
      <router-view />
    </main>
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
import { useApi } from '../composables/useApi'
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
const { logout } = useApi()
const drawerOpen = ref(false)

async function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    await logout()
    router.push('/login')
  } else if (cmd === 'account') {
    router.push('/settings/account')
  }
}
</script>

<style scoped>
/* ===== Desktop Sidebar ===== */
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

/* ===== Mobile Shell ===== */
.mobile-shell { display:flex; flex-direction:column; height:100dvh; background:var(--theme-bg); }
.mobile-header { display:flex; align-items:center; gap:8px; padding:0 12px; height:48px; background:var(--theme-header-bg); border-bottom:1px solid var(--theme-border); color:var(--theme-text); flex-shrink:0; }
.mobile-main { flex:1; overflow-y:auto; padding:12px; }
.mobile-shell .mobile-main { padding-bottom:68px; }
</style>
