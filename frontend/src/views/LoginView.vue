<template>
  <div class="flex items-center justify-center min-h-screen" style="background: var(--theme-bg)">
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
        <el-button type="primary" native-type="submit" :loading="loading" class="w-full">登录</el-button>
      </el-form>
      <div class="my-3 text-center text-xs" style="color: var(--theme-text-muted)">── 或 ──</div>
      <el-button class="w-full" :loading="passkeyLoading" @click="handlePasskeyLogin">
        使用 Passkey 登录
      </el-button>
      <div class="text-center mt-4">
        <router-link to="/register" class="text-sm" style="color: var(--theme-accent)">没有账号？注册</router-link>
      </div>
    </el-card>

    <!-- Password prompt after passkey auth (needed to derive encryption key) -->
    <el-dialog v-model="showPasswordPrompt" title="输入密码以解锁数据" width="380" :close-on-click-modal="false">
      <p class="text-sm mb-3" style="color: var(--theme-text-muted)">Passkey 验证成功。请输入密码以解密您的数据：</p>
      <el-input v-model="unlockPassword" type="password" show-password placeholder="输入密码" @keyup.enter="handleUnlock" />
      <template #footer>
        <el-button type="primary" :loading="unlocking" @click="handleUnlock">解锁</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'
import { useApi } from '../composables/useApi'
import { loginWithPasskey } from '../utils/webauthn'
import { ElMessage } from 'element-plus'

const router = useRouter()
const auth = useAuthStore()
const crypto = useCryptoStore()
const { request } = useApi()
const username = ref('')
const password = ref('')
const loading = ref(false)
const passkeyLoading = ref(false)

// Passkey unlock state
const showPasswordPrompt = ref(false)
const unlockPassword = ref('')
const unlocking = ref(false)
let passkeyLoginData: any = null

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

async function handlePasskeyLogin() {
  if (!username.value) {
    ElMessage.warning('请先输入用户名')
    return
  }
  passkeyLoading.value = true
  try {
    const options = await request('/auth/passkey/login/options', {
      method: 'POST',
      body: JSON.stringify({ username: username.value }),
    })
    const credential = await loginWithPasskey(options)
    const data = await request('/auth/passkey/login/verify', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, credential }),
    })
    // Passkey verified — check if passkey-only mode (blob_key returned)
    auth.setAuth(data.token, data.role)
    if (data.passkey_only && data.blob_key) {
      // Passkey-only mode: use server-returned blob key directly
      await crypto.unlockWithBlobKey(data.blob_key, data.salt, data.iv, data.encrypted_blob)
      router.push('/')
    } else {
      // Normal mode: need password to derive encryption key
      passkeyLoginData = data
      showPasswordPrompt.value = true
    }
  } catch (e: any) {
    if (e.name === 'NotAllowedError') {
      ElMessage.warning('Passkey 登录被取消')
    } else {
      ElMessage.error('Passkey 登录失败：' + (e.message || '未知错误'))
    }
  } finally {
    passkeyLoading.value = false
  }
}

async function handleUnlock() {
  if (!unlockPassword.value) return
  unlocking.value = true
  try {
    await crypto.unlock(unlockPassword.value, passkeyLoginData.salt, passkeyLoginData.iv, passkeyLoginData.encrypted_blob)
    showPasswordPrompt.value = false
    router.push('/')
  } catch {
    ElMessage.error('密码错误或数据解密失败')
  } finally {
    unlocking.value = false
  }
}
</script>
