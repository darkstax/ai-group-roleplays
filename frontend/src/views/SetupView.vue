<template>
  <div class="flex items-center justify-center min-h-screen" style="background: var(--theme-bg)">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">首次管理员设置</h2>
      </template>
      <el-form v-if="!setupComplete">
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password @keyup.enter="handleSetup" />
        </el-form-item>
        <el-button type="primary" :loading="loading" class="w-full" @click="handleSetup">创建管理员</el-button>
      </el-form>
      <div v-else class="text-center">
        <p class="mb-4" style="color: var(--theme-success)">管理员创建成功！</p>
        <router-link to="/">
          <el-button type="primary">进入控制台</el-button>
        </router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const cryptoStore = useCryptoStore()
const { request } = useApi()
const username = ref('')
const password = ref('')
const loading = ref(false)
const setupComplete = ref(false)

onMounted(async () => {
  const status = await request('/setup/status')
  if (status.setup_complete) {
    router.push('/login')
  }
})

async function handleSetup() {
  if (loading.value) return
  const token = route.query.token as string
  if (!token) {
    ElMessage.error('缺少设置 token')
    return
  }
  if (password.value.length < 8 || password.value.length > 128) {
    ElMessage.warning('密码长度必须为 8–128 个字符')
    return
  }
  loading.value = true
  try {
    const saltArray = window.crypto.getRandomValues(new Uint8Array(16))
    const salt = btoa(String.fromCharCode(...saltArray))
    const key = await cryptoStore.deriveKey(password.value, salt)
    const emptyBlob = { api_keys: {}, custom_providers: [], characters: [], world_books: [] }
    const { encrypted, iv } = await cryptoStore.encrypt(JSON.stringify(emptyBlob), key)

    const data = await request('/setup/init', {
      method: 'POST',
      body: JSON.stringify({ token, username: username.value, password: password.value, encrypted_blob: encrypted, salt, iv }),
    })
    auth.setAuth(data.token, 'admin', data.refresh_token)
    await cryptoStore.unlock(password.value, salt, iv, encrypted)
    setupComplete.value = true
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>
