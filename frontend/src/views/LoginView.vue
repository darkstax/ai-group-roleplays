<template>
  <div class="flex items-center justify-center min-h-screen" style="background: var(--theme-bg)">
    <el-card class="w-96">
      <template #header>
        <h2 class="text-xl font-bold text-center">AI Group Roleplays</h2>
      </template>
      <el-form>
        <el-form-item label="用户名">
          <el-input v-model="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password @keyup.enter="handleLogin" />
        </el-form-item>
        <el-button type="primary" :loading="loading" class="w-full" @click="handleLogin">登录</el-button>
      </el-form>
      <div class="my-3 text-center text-xs" style="color: var(--theme-text-muted)">── 或 ──</div>
      <el-button class="w-full" :loading="passkeyLoading" @click="handlePasskeyLogin">
        使用 Passkey 登录
      </el-button>
      <div class="flex justify-between mt-4 text-sm">
        <router-link to="/register" style="color: var(--theme-accent)">没有账号？注册</router-link>
        <a href="#" @click.prevent="showRecovery = true" style="color: var(--theme-text-muted)">忘记密码？</a>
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

    <!-- Recovery key dialog -->
    <el-dialog v-model="showRecovery" title="恢复密钥重置" width="420" :close-on-click-modal="false">
      <p class="text-sm mb-3" style="color: var(--theme-text-muted)">
        恢复会重置加密账户数据并删除原有房间和消息，同时移除 TOTP、Passkey 和 SSH 登录方式；角色卡与世界书素材仍会保留。
      </p>
      <el-form label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="recoveryUsername" placeholder="输入用户名" />
        </el-form-item>
        <el-form-item label="恢复密钥">
          <el-input v-model="recoveryKey" placeholder="输入恢复密钥" />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="recoveryNewPassword" type="password" show-password placeholder="设置新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showRecovery = false">取消</el-button>
        <el-button type="primary" :loading="recovering" @click="handleRecovery">重置密码</el-button>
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

// Recovery state
const showRecovery = ref(false)
const recoveryUsername = ref('')
const recoveryKey = ref('')
const recoveryNewPassword = ref('')
const recovering = ref(false)

async function handleLogin() {
  loading.value = true
  try {
    const data = await request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
      autoLogout: false,
      skipRefresh: true,
    })
    auth.setAuth(data.token, data.role, data.refresh_token)
    await crypto.unlock(password.value, data.salt, data.iv, data.encrypted_blob)
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

async function handlePasskeyLogin() {
  passkeyLoading.value = true
  try {
    // Usernameless flow: server returns all passkey credentials
    const options = await request('/auth/passkey/login/options', {
      method: 'POST',
      body: JSON.stringify({ username: username.value || '' }),
      autoLogout: false,
      skipRefresh: true,
    })
    const credential = await loginWithPasskey(options)
    const data = await request('/auth/passkey/login/verify', {
      method: 'POST',
      body: JSON.stringify({ username: username.value || '', credential }),
      autoLogout: false,
      skipRefresh: true,
    })
    // Passkey verified — check if passkey-only mode (blob_key returned)
    auth.setAuth(data.token, data.role, data.refresh_token)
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

async function handleRecovery() {
  if (!recoveryUsername.value.trim()) {
    ElMessage.warning('请输入用户名')
    return
  }
  if (!recoveryKey.value.trim()) {
    ElMessage.warning('请输入恢复密钥')
    return
  }
  if (!recoveryNewPassword.value) {
    ElMessage.warning('请输入新密码')
    return
  }
  if (recoveryNewPassword.value.length < 8 || recoveryNewPassword.value.length > 128) {
    ElMessage.warning('新密码长度必须为 8–128 个字符')
    return
  }

  recovering.value = true
  try {
    // Derive new encryption key from new password
    const { salt, iv, encrypted } = await crypto.createEmptyBlob(recoveryNewPassword.value)

    await request('/auth/recovery', {
      method: 'POST',
      body: JSON.stringify({
        username: recoveryUsername.value.trim(),
        recovery_key: recoveryKey.value.trim(),
        new_password: recoveryNewPassword.value,
        new_encrypted_blob: encrypted,
        salt,
        iv,
      }),
    })

    ElMessage.success('账户已恢复，请使用新密码登录并重新配置其他登录方式')
    showRecovery.value = false
    recoveryKey.value = ''
    recoveryNewPassword.value = ''
    // Pre-fill username
    username.value = recoveryUsername.value.trim()
  } catch (e: any) {
    ElMessage.error('恢复失败：' + (e.message || '未知错误'))
  } finally {
    recovering.value = false
  }
}
</script>
