<template>
  <nav class="tabbar">
    <router-link v-for="tab in tabs" :key="tab.path" :to="tab.path" class="tab-item"
      :class="{ active: $route.path === tab.path || (tab.activeIf && tab.activeIf($route.path)) }">
      <el-icon :size="20"><component :is="tab.icon" /></el-icon>
      <span class="tab-label">{{ tab.label }}</span>
    </router-link>
  </nav>
</template>
<script setup lang="ts">
import { computed } from 'vue'
import { House, ChatDotRound, Collection, Connection, Setting } from '@element-plus/icons-vue'
interface Tab { path: string; label: string; icon: any; activeIf?: (path: string) => boolean }
const tabs = computed<Tab[]>(() => {
  const items: Tab[] = [
    { path: '/', label: '首页', icon: House },
    { path: '/rooms', label: '房间', icon: ChatDotRound },
    { path: '/library/characters', label: '角色', icon: Collection, activeIf: (p: string) => p.startsWith('/library') },
    { path: '/providers', label: '供应商', icon: Connection },
    { path: '/settings/account', label: '设置', icon: Setting },
  ]
  return items
})
</script>
<style scoped>
.tabbar { position:fixed; bottom:0; left:0; right:0; height:56px; background:var(--theme-sidebar-bg); border-top:1px solid var(--theme-border); display:flex; justify-content:space-around; align-items:center; z-index:1000; padding-bottom:env(safe-area-inset-bottom); }
.tab-item { display:flex; flex-direction:column; align-items:center; gap:2px; color:var(--theme-text-muted); text-decoration:none; padding:6px 8px; border-radius:8px; transition:color 0.2s; min-width:0; }
.tab-item.active { color:var(--theme-accent); }
.tab-label { font-size:9px; line-height:1.1; }
</style>
