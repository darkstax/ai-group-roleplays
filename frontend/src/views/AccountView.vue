<template>
  <div class="p-6 max-w-2xl mx-auto space-y-6">
    <!-- User Info Card -->
    <el-card>
      <template #header>
        <span class="font-bold">账户信息</span>
      </template>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="用户名">{{ userInfo.username }}</el-descriptions-item>
        <el-descriptions-item label="角色">
          <el-tag :type="userInfo.role === 'admin' ? 'danger' : 'info'" size="small">
            {{ userInfo.role === 'admin' ? '管理员' : '用户' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="TOTP 两步验证">
          <el-tag v-if="userInfo.totp_enabled" type="success" size="small">已启用</el-tag>
          <el-tag v-else type="warning" size="small">未启用</el-tag>
        </el-descriptions-item>
      </el-descriptions>
    </el-card>

    <!-- Change Password -->
    <el-card>
      <template #header>
        <span class="font-bold">修改密码</span>
      </template>
      <el-form
        ref="pwFormRef"
        :model="pwForm"
        :rules="pwRules"
        label-width="100px"
        @submit.prevent="handleChangePassword"
      >
        <el-form-item label="当前密码" prop="oldPassword">
          <el-input v-model="pwForm.oldPassword" type="password" show-password placeholder="输入当前密码" />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="pwForm.newPassword" type="password" show-password placeholder="输入新密码" />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input v-model="pwForm.confirmPassword" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="pwLoading" @click="handleChangePassword">
            修改密码
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- TOTP Section -->
    <el-card>
      <template #header>
        <span class="font-bold">TOTP 两步验证</span>
      </template>

      <!-- Already enabled -->
      <template v-if="userInfo.totp_enabled">
        <el-alert title="TOTP 已启用" type="success" :closable="false" show-icon />
      </template>

      <!-- Not enabled - setup flow -->
      <template v-else>
        <div v-if="!totpSetup.uri">
          <p class="text-sm mb-4" style="color: var(--theme-text-muted)">
            启用 TOTP 两步验证后，登录时需要输入动态验证码，提升账户安全性。
          </p>
          <el-button type="primary" :loading="totpSetup.loading" @click="handleFetchTotpUri">
            设置 TOTP
          </el-button>
        </div>

        <div v-else class="space-y-4">
          <el-alert
            title="请使用身份验证器应用扫描以下信息"
            type="info"
            :closable="false"
            show-icon
          />
          <div class="rounded p-4 break-all" style="background: var(--theme-surface)">
            <p class="text-xs mb-1" style="color: var(--theme-text-muted)">TOTP URI（复制到验证器应用）：</p>
            <p class="text-sm font-mono select-all" style="color: var(--theme-text-secondary)">{{ totpSetup.uri }}</p>
          </div>
          <el-form @submit.prevent="handleVerifyTotp">
            <el-form-item label="验证码">
              <el-input
                v-model="totpSetup.code"
                maxlength="6"
                placeholder="输入 6 位验证码"
                class="w-48"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="success" :loading="totpSetup.verifying" @click="handleVerifyTotp">
                验证并启用
              </el-button>
              <el-button @click="cancelTotpSetup">取消</el-button>
            </el-form-item>
          </el-form>
        </div>
      </template>
    </el-card>

    <!-- Passkey Section -->
    <el-card class="mt-4">
      <template #header>
        <span class="font-bold">Passkey 通行密钥</span>
      </template>

      <template v-if="userInfo.passkey_enabled">
        <el-alert title="Passkey 已启用" type="success" :closable="false" show-icon />
        <el-button type="primary" class="mt-4" :loading="passkeyLoading" @click="handleRegisterPasskey">
          添加更多 Passkey
        </el-button>

        <div class="mt-4">
          <el-divider />
          <div class="flex items-center justify-between">
            <div>
              <div class="font-medium">Passkey 唯一登录</div>
              <div class="text-xs mt-1" style="color: var(--theme-text-muted)">
                开启后，Passkey 登录无需再输入密码解锁数据。
                <el-tag size="small" type="warning" class="ml-1">安全性降低</el-tag>
              </div>
            </div>
            <el-switch v-model="passkeyOnly" :loading="passkeyOnlyLoading" @change="handlePasskeyOnlyToggle" />
          </div>
        </div>
      </template>

      <template v-else>
        <p class="text-sm mb-4" style="color: var(--theme-text-muted)">
          使用 Passkey（指纹、面部识别或安全密钥）登录，无需输入密码。
        </p>
        <el-button type="primary" :loading="passkeyLoading" @click="handleRegisterPasskey">
          注册 Passkey
        </el-button>
      </template>
    </el-card>

    <!-- SSH Key Section (Admin only) -->
    <el-card v-if="isAdmin" class="mt-4">
      <template #header>
        <span class="font-bold">SSH 密钥认证</span>
      </template>
      <p class="text-sm mb-3" style="color: var(--theme-text-muted)">
        注册 SSH 公钥后，可通过私钥签名进行无密码管理认证（自动获得 elevated 权限）。
      </p>
      <div v-if="sshKeys.length > 0" class="mb-3">
        <div v-for="key in sshKeys" :key="key.fingerprint" class="flex items-center justify-between py-1">
          <div>
            <el-tag size="small" class="mr-2">{{ key.key_type }}</el-tag>
            <code class="text-xs" style="color: var(--theme-text-muted)">{{ key.fingerprint }}</code>
          </div>
          <el-button type="danger" size="small" link @click="removeSshKey(key.fingerprint)">删除</el-button>
        </div>
        <el-divider />
      </div>
      <div class="flex gap-2">
        <el-input v-model="newSshKey" type="textarea" :rows="3" placeholder="粘贴 SSH 公钥（ssh-ed25519 或 ssh-rsa）" class="flex-1" />
      </div>
      <el-button type="primary" class="mt-2" :loading="sshLoading" @click="registerSshKey">添加公钥</el-button>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useAuthStore } from '../stores/auth'
import { registerPasskey } from '../utils/webauthn'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'

const { request } = useApi()
const crypto = useCryptoStore()
const auth = useAuthStore()
const isAdmin = computed(() => auth.isAdmin)

// ---------- User Info ----------
const userInfo = reactive({
  id: 0,
  username: '',
  role: '',
  totp_enabled: false,
  passkey_enabled: false,
  passkey_only_enabled: false,
})

// ---------- Change Password ----------
const pwFormRef = ref<FormInstance>()
const pwLoading = ref(false)
const pwForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

const pwRules: FormRules = {
  oldPassword: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '密码至少 8 个字符', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    {
      validator: (_rule: any, value: string, callback: (err?: Error) => void) => {
        if (value !== pwForm.newPassword) {
          callback(new Error('两次输入的密码不一致'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
}

async function handleChangePassword() {
  if (!pwFormRef.value) return
  const valid = await pwFormRef.value.validate().catch(() => false)
  if (!valid) return
  pwLoading.value = true
  try {
    // Restore existing blob
    const blob = await crypto.tryRestore()
    if (!blob) {
      ElMessage.error('无法恢复加密数据，请重新登录')
      return
    }

    // Generate new salt and derive key from new password
    const newSaltArray = window.crypto.getRandomValues(new Uint8Array(16))
    const newSalt = btoa(String.fromCharCode(...newSaltArray))
    const newKey = await crypto.deriveKey(pwForm.newPassword, newSalt)

    // Re-encrypt blob with new key
    const { encrypted, iv } = await crypto.encrypt(JSON.stringify(blob), newKey)

    const session = await request('/users/me/change-password', {
      method: 'POST',
      body: JSON.stringify({
        old_password: pwForm.oldPassword,
        new_password: pwForm.newPassword,
        new_encrypted_blob: encrypted,
        salt: newSalt,
        iv,
      }),
    })

    // Update local storage so session stays valid
    localStorage.setItem('encrypted_blob', encrypted)
    localStorage.setItem('salt', newSalt)
    localStorage.setItem('iv', iv)
    const rawKey = await window.crypto.subtle.exportKey('raw', newKey)
    sessionStorage.setItem('derived_key', btoa(String.fromCharCode(...new Uint8Array(rawKey))))
    crypto.derivedKey = newKey
    auth.setToken(session.token)
    auth.setRefreshToken(session.refresh_token)

    ElMessage.success('密码修改成功')
    pwForm.oldPassword = ''
    pwForm.newPassword = ''
    pwForm.confirmPassword = ''
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    pwLoading.value = false
  }
}

// ---------- TOTP ----------
const totpSetup = reactive({
  loading: false,
  uri: '',
  secret: '',
  code: '',
  verifying: false,
})

async function handleFetchTotpUri() {
  totpSetup.loading = true
  try {
    const data = await request('/auth/totp/uri')
    totpSetup.secret = data.secret
    totpSetup.uri = data.uri
  } catch (e: any) {
    ElMessage.error('获取 TOTP 信息失败：' + e.message)
  } finally {
    totpSetup.loading = false
  }
}

async function handleVerifyTotp() {
  if (totpSetup.code.length !== 6) {
    ElMessage.warning('请输入 6 位验证码')
    return
  }
  totpSetup.verifying = true
  try {
    await request('/auth/totp/setup', {
      method: 'POST',
      body: JSON.stringify({ secret: totpSetup.secret, code: totpSetup.code }),
    })
    userInfo.totp_enabled = true
    ElMessage.success('TOTP 已启用')
    totpSetup.uri = ''
    totpSetup.secret = ''
    totpSetup.code = ''
  } catch (e: any) {
    ElMessage.error('验证失败：' + e.message)
  } finally {
    totpSetup.verifying = false
  }
}

function cancelTotpSetup() {
  totpSetup.uri = ''
  totpSetup.secret = ''
  totpSetup.code = ''
}

// ---------- Passkey ----------
const passkeyLoading = ref(false)
const passkeyOnly = ref(false)
const passkeyOnlyLoading = ref(false)

// Sync passkeyOnly after userInfo is loaded
onMounted(async () => {
  try {
    const data = await request('/users/me')
    Object.assign(userInfo, data)
    passkeyOnly.value = !!data.passkey_only_enabled
    await loadSshKeys()
  } catch (e: any) {
    ElMessage.error('获取用户信息失败：' + e.message)
  }
})

async function handlePasskeyOnlyToggle(enabled: boolean | string | number) {
  passkeyOnlyLoading.value = true
  try {
    if (enabled) {
      const blobKey = await crypto.exportBlobKey()
      await request('/auth/passkey-only/enable', {
        method: 'POST',
        body: JSON.stringify({ blob_key: blobKey }),
      })
      ElMessage.success('Passkey 唯一登录已开启')
    } else {
      await request('/auth/passkey-only/disable', { method: 'POST' })
      ElMessage.success('Passkey 唯一登录已关闭')
    }
    userInfo.passkey_only_enabled = !!enabled
  } catch (e: any) {
    passkeyOnly.value = !enabled
    ElMessage.error('操作失败：' + (e.message || '未知错误'))
  } finally {
    passkeyOnlyLoading.value = false
  }
}

async function handleRegisterPasskey() {
  passkeyLoading.value = true
  try {
    const options = await request('/auth/passkey/register/options', { method: 'POST' })
    const credential = await registerPasskey(options)
    await request('/auth/passkey/register/verify', {
      method: 'POST',
      body: JSON.stringify(credential),
    })
    userInfo.passkey_enabled = true
    ElMessage.success('Passkey 注册成功')
  } catch (e: any) {
    if (e.name === 'NotAllowedError') {
      ElMessage.warning('Passkey 注册被取消')
    } else {
      ElMessage.error('Passkey 注册失败：' + (e.message || '未知错误'))
    }
  } finally {
    passkeyLoading.value = false
  }
}

// ---------- SSH Keys (Admin only) ----------
const sshKeys = ref<{ fingerprint: string; key_type: string }[]>([])
const newSshKey = ref('')
const sshLoading = ref(false)

async function loadSshKeys() {
  try {
    sshKeys.value = await request('/auth/ssh/keys')
  } catch {}
}

async function registerSshKey() {
  if (!newSshKey.value.trim()) {
    ElMessage.warning('请输入 SSH 公钥')
    return
  }
  sshLoading.value = true
  try {
    const resp = await request('/auth/ssh/register', {
      method: 'POST',
      body: JSON.stringify({ key_content: newSshKey.value.trim() }),
    })
    ElMessage.success(`公钥已注册 (${resp.fingerprint})`)
    newSshKey.value = ''
    await loadSshKeys()
  } catch (e: any) {
    ElMessage.error('注册失败：' + (e.message || '未知错误'))
  } finally {
    sshLoading.value = false
  }
}

async function removeSshKey(fingerprint: string) {
  try {
    await ElMessageBox.confirm('确定删除此 SSH 公钥？', '确认')
  } catch { return }
  try {
    await request(`/auth/ssh/keys/${encodeURIComponent(fingerprint)}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    await loadSshKeys()
  } catch (e: any) {
    ElMessage.error('删除失败：' + e.message)
  }
}
</script>
