<template>
  <el-dialog
    v-model="visible"
    title="需要提权认证"
    width="min(420px, calc(100vw - 32px))"
    :close-on-click-modal="false"
  >
    <div v-loading="profileLoading">
      <p class="mb-3 text-sm" style="color: var(--theme-text-secondary)">
        请选择可用于当前会话的提权认证方式。
      </p>

      <template v-if="methodOptions.length > 0">
        <el-radio-group v-model="elevateMethod" class="mb-4 elevation-options">
          <el-radio v-for="option in methodOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </el-radio>
        </el-radio-group>
        <el-input
          v-if="elevateMethod === 'totp'"
          v-model="elevateCode"
          maxlength="6"
          inputmode="numeric"
          placeholder="输入 6 位验证码"
          @keyup.enter="doElevate"
        />
        <el-input
          v-else-if="elevateMethod === 'password'"
          v-model="elevatePassword"
          type="password"
          show-password
          placeholder="输入登录密码"
          @keyup.enter="doElevate"
        />
        <p v-else class="text-sm" style="color: var(--theme-text-muted)">
          点击验证后完成 Passkey 认证。
        </p>
      </template>

      <el-alert
        v-else-if="profileLoaded"
        type="warning"
        :closable="false"
        title="尚未配置可用于提权的其他认证方式"
        description="请先在个人设置中启用 TOTP 或 Passkey，再返回管理员页面。"
      />
    </div>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button v-if="methodOptions.length === 0" type="primary" @click="goToAccount">
        前往个人设置
      </el-button>
      <el-button
        v-else
        type="primary"
        :loading="elevating"
        :disabled="profileLoading || !elevateMethod"
        @click="doElevate"
      >
        验证
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import { getAuthMethod } from '../utils/auth'
import { loginWithPasskey } from '../utils/webauthn'

type ElevationMethod = 'totp' | 'password' | 'passkey'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  elevated: []
}>()

const router = useRouter()
const auth = useAuthStore()
const { request } = useApi()

const profileLoading = ref(false)
const profileLoaded = ref(false)
const totpEnabled = ref(false)
const passkeyEnabled = ref(false)
const elevateMethod = ref<ElevationMethod | ''>('')
const elevatePassword = ref('')
const elevateCode = ref('')
const elevating = ref(false)

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value),
})

const methodOptions = computed<Array<{ value: ElevationMethod; label: string }>>(() => {
  const currentMethod = getAuthMethod()
  const options: Array<{ value: ElevationMethod; label: string }> = []
  if (totpEnabled.value && currentMethod !== 'totp') {
    options.push({ value: 'totp', label: 'TOTP 验证码' })
  }
  if (currentMethod !== 'password') {
    options.push({ value: 'password', label: '密码' })
  }
  // The backend permits Passkey re-verification because it includes user presence/verification.
  if (passkeyEnabled.value) {
    options.push({ value: 'passkey', label: 'Passkey' })
  }
  return options
})

watch(
  () => props.modelValue,
  (isOpen) => {
    if (isOpen) void loadProfile()
    else resetInputs()
  },
)

function resetInputs() {
  elevatePassword.value = ''
  elevateCode.value = ''
}

async function loadProfile() {
  profileLoading.value = true
  profileLoaded.value = false
  try {
    const profile = await request('/users/me')
    totpEnabled.value = Boolean(profile.totp_enabled)
    passkeyEnabled.value = Boolean(profile.passkey_enabled)
  } catch (error: any) {
    totpEnabled.value = false
    passkeyEnabled.value = false
    ElMessage.error('无法读取可用认证方式：' + (error.message || '未知错误'))
  } finally {
    profileLoaded.value = true
    profileLoading.value = false
    elevateMethod.value = methodOptions.value[0]?.value ?? ''
  }
}

async function doElevate() {
  if (!elevateMethod.value) return
  if (elevateMethod.value === 'totp' && !/^\d{6}$/.test(elevateCode.value)) {
    ElMessage.warning('请输入 6 位验证码')
    return
  }
  if (elevateMethod.value === 'password' && !elevatePassword.value) {
    ElMessage.warning('请输入登录密码')
    return
  }

  elevating.value = true
  try {
    const body: Record<string, unknown> = { method: elevateMethod.value }
    if (elevateMethod.value === 'totp') {
      body.code = elevateCode.value
    } else if (elevateMethod.value === 'password') {
      body.password = elevatePassword.value
    } else {
      const options = await request('/auth/passkey/elevation/options', {
        method: 'POST',
        autoLogout: false,
        skipRefresh: true,
      })
      body.passkey_credential = await loginWithPasskey(options)
    }

    const data = await request('/auth/admin/upgrade', {
      method: 'POST',
      body: JSON.stringify(body),
      autoLogout: false,
      skipRefresh: true,
    })
    if (typeof data.token !== 'string') throw new Error('服务端未返回提权令牌')

    auth.setToken(data.token)
    visible.value = false
    ElMessage.success('提权成功')
    emit('elevated')
  } catch (error: any) {
    if (error.name === 'NotAllowedError') {
      ElMessage.warning('Passkey 认证已取消')
    } else if (error.message === '登录已过期，请重新登录') {
      ElMessageBox.confirm('会话已失效，请重新登录后再试。', '提示', {
        confirmButtonText: '重新登录',
        cancelButtonText: '取消',
        type: 'warning',
      }).then(() => {
        auth.logout()
        window.location.href = '/login'
      }).catch(() => {})
    } else if (error.message?.includes('Must use a different factor')) {
      ElMessage.error('当前登录方式不能用于提权，请选择其他认证方式')
    } else {
      ElMessage.error('提权失败：' + (error.message || '认证失败'))
    }
  } finally {
    elevating.value = false
  }
}

function goToAccount() {
  visible.value = false
  router.push('/settings/account')
}
</script>

<style scoped>
.elevation-options {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
</style>
