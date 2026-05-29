<template>
  <div class="flex items-center justify-center min-h-screen bg-gradient-to-br from-slate-900 to-slate-700">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">AI Group Roleplays</h2>
      </template>
      <el-form @submit.prevent="handleLogin">
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password />
        </el-form-item>
        <el-button type="primary" native-type="submit" @click="handleLogin" :loading="loading" class="w-full">登录</el-button>
      </el-form>
      <div class="text-center mt-4">
        <router-link to="/register" class="text-blue-400 text-sm">没有账号？注册</router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'

const router = useRouter()
const auth = useAuthStore()
const crypto = useCryptoStore()
const { request } = useApi()
const username = ref('')
const password = ref('')
const loading = ref(false)

async function handleLogin() {
  loading.value = true
  try {
    const data = await request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    auth.setAuth(data.token, data.role)
    await crypto.unlock(password.value, data.salt, data.iv, data.encrypted_blob)
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
