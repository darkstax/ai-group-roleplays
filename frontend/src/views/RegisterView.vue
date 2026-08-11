<template>
  <div class="flex items-center justify-center min-h-screen" style="background: var(--theme-bg)">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">注册</h2>
      </template>
      <el-form>
        <el-form-item label="邀请码">
          <el-input v-model="inviteCode" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password @keyup.enter="handleRegister" />
        </el-form-item>
        <el-button type="primary" :loading="loading" class="w-full" @click="handleRegister">注册</el-button>
      </el-form>
      <div class="text-center mt-4">
        <router-link to="/login" class="text-sm" style="color: var(--theme-accent)">已有账号？登录</router-link>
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
const inviteCode = ref('')
const username = ref('')
const password = ref('')
const loading = ref(false)

async function handleRegister() {
  if (loading.value) return
  if (password.value.length < 8 || password.value.length > 128) {
    ElMessage.warning('密码长度必须为 8–128 个字符')
    return
  }
  loading.value = true
  try {
    const saltArray = window.crypto.getRandomValues(new Uint8Array(16))
    const salt = btoa(String.fromCharCode(...saltArray))
    const key = await crypto.deriveKey(password.value, salt)
    const emptyBlob = { api_keys: {}, custom_providers: [], characters: [], world_books: [] }
    const { encrypted, iv } = await crypto.encrypt(JSON.stringify(emptyBlob), key)

    const data = await request('/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        username: username.value,
        password: password.value,
        invite_code: inviteCode.value,
        encrypted_blob: encrypted,
        salt,
        iv,
      }),
    })
    auth.setAuth(data.token, 'user', data.refresh_token)
    await crypto.unlock(password.value, salt, iv, encrypted)
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
