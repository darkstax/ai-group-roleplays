<template>
  <el-drawer v-model="visible" direction="ltr" size="220px" :with-header="false" :close-on-click-modal="true">
    <div class="drawer-content">
      <div class="drawer-brand">AI Group RP</div>
      <el-menu :default-active="route.path" router @select="visible = false">
        <el-menu-item index="/"><el-icon><House /></el-icon><template #title>仪表盘</template></el-menu-item>
        <el-menu-item index="/rooms"><el-icon><ChatDotRound /></el-icon><template #title>房间管理</template></el-menu-item>
        <el-sub-menu index="library"><template #title><el-icon><Collection /></el-icon><span>角色库</span></template>
          <el-menu-item index="/library/characters">角色卡</el-menu-item>
          <el-menu-item index="/library/worldbooks">世界书</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/providers"><el-icon><Connection /></el-icon><template #title>提供商</template></el-menu-item>
        <el-menu-item index="/settings/account"><el-icon><User /></el-icon><template #title>个人设置</template></el-menu-item>
        <el-sub-menu v-if="auth.isAdmin" index="admin"><template #title><el-icon><Setting /></el-icon><span>系统管理</span></template>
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
const route = useRoute(); const auth = useAuthStore()
const visible = defineModel<boolean>({ required: true })
</script>
<style scoped>
.drawer-content { padding:16px 0; }
.drawer-brand { padding:0 16px 16px; font-size:16px; font-weight:700; color:var(--theme-text); border-bottom:1px solid var(--theme-border); margin-bottom:8px; }
.drawer-content :deep(.el-menu) { border-right:none; background:transparent; }
</style>
