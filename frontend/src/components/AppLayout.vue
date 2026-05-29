<template>
  <el-container class="h-screen">
    <el-aside width="220px" class="bg-slate-800 text-white">
      <div class="p-4 text-lg font-bold border-b border-slate-700">AI Group RP</div>
      <el-menu :default-active="$route.path" router background-color="#1e293b" text-color="#e2e8f0" active-text-color="#3b82f6">
        <el-menu-item index="/">
          <span>仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/rooms">
          <span>房间管理</span>
        </el-menu-item>
        <el-sub-menu index="library">
          <template #title>角色库</template>
          <el-menu-item index="/library/characters">角色卡</el-menu-item>
          <el-menu-item index="/library/worldbooks">世界书</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/providers">
          <span>提供商</span>
        </el-menu-item>
        <el-sub-menu v-if="auth.isAdmin" index="admin">
          <template #title>系统管理</template>
          <el-menu-item index="/admin/invites">邀请码</el-menu-item>
          <el-menu-item index="/admin/users">账号</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="flex items-center justify-between border-b bg-white">
        <span class="text-lg">{{ $route.meta.title || '' }}</span>
        <el-dropdown @command="handleCommand">
          <span class="cursor-pointer">{{ auth.isAdmin ? '管理员' : '用户' }} ▼</span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="account">个人设置</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="bg-gray-50">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'account') {
    router.push('/settings/account')
  }
}
</script>
