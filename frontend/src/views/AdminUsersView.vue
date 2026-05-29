<template>
  <div>
    <h2 class="text-xl font-bold mb-4">用户管理</h2>

    <el-table :data="users" stripe v-loading="loading">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="160" />
      <el-table-column label="角色" width="100">
        <template #default="{ row }">
          <el-tag :type="row.role === 'admin' ? 'danger' : 'primary'" size="small">{{ row.role }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="TOTP" width="80" align="center">
        <template #default="{ row }">
          <el-icon v-if="row.totp_enabled" color="#67c23a"><CircleCheckFilled /></el-icon>
          <el-icon v-else color="#c0c4cc"><CircleClose /></el-icon>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="注册时间" width="200">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button size="small" @click="generateRecovery(row.id)">生成恢复密钥</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Recovery key dialog -->
    <el-dialog v-model="showRecovery" title="恢复密钥" width="480">
      <el-alert type="warning" :closable="false" class="mb-4">
        <template #title>请立即复制此密钥，关闭后将无法再次查看！</template>
      </el-alert>
      <div class="flex items-center gap-2 p-3 rounded" style="background: var(--theme-bg)">
        <code class="flex-1 text-sm break-all">{{ recoveryKey }}</code>
        <el-button size="small" @click="copyKey">复制</el-button>
      </div>
      <template #footer>
        <el-button type="primary" @click="showRecovery = false">我已复制，关闭</el-button>
      </template>
    </el-dialog>

    <!-- Elevated auth dialog -->
    <el-dialog v-model="showElevate" title="需要提权认证" width="420" :close-on-click-modal="false">
      <p class="mb-3 text-sm" style="color: var(--theme-text-secondary)">
        你当前使用 <b>{{ loginMethodLabel }}</b> 登录，请选择另一种方式完成二次验证：
      </p>
      <el-radio-group v-model="elevateMethod" class="mb-4">
        <el-radio v-if="loginMethod !== 'totp'" value="totp">TOTP 验证码</el-radio>
        <el-radio v-if="loginMethod !== 'password'" value="password">密码</el-radio>
        <el-radio value="passkey">Passkey</el-radio>
      </el-radio-group>
      <el-input v-if="elevateMethod === 'totp'"
        v-model="elevateCode" maxlength="6" placeholder="输入 6 位验证码" @keyup.enter="doElevate" />
      <el-input v-else-if="elevateMethod === 'password'"
        v-model="elevatePassword" type="password" show-password placeholder="输入登录密码" @keyup.enter="doElevate" />
      <p v-else class="text-sm" style="color: var(--theme-text-muted)">点击「验证」后按提示完成 Passkey 认证</p>
      <template #footer>
        <el-button @click="showElevate = false">取消</el-button>
        <el-button type="primary" :loading="elevating" @click="doElevate">验证</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useAuthStore } from '../stores/auth'
import { getAuthMethod } from '../utils/auth'
import { loginWithPasskey } from '../utils/webauthn'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, CircleClose } from '@element-plus/icons-vue'

const { request } = useApi()
const auth = useAuthStore()

const users = ref<any[]>([])
const loading = ref(false)
const showRecovery = ref(false)
const recoveryKey = ref('')

const showElevate = ref(false)
const elevatePassword = ref('')
const elevateCode = ref('')
const elevating = ref(false)
let pendingAction: (() => Promise<void>) | null = null

const elevateMethod = ref(getAuthMethod() === 'totp' ? 'password' : 'totp')
const loginMethod = computed(() => getAuthMethod())
const loginMethodLabel = computed(() => loginMethod.value === 'password' ? '密码' : loginMethod.value === 'totp' ? 'TOTP 验证码' : 'Passkey')

onMounted(() => fetchUsers())

async function fetchUsers() {
  loading.value = true
  try {
    users.value = await request('/admin/users')
  } catch (err: any) {
    if (err.message?.includes('Elevated')) {
      pendingAction = fetchUsers
      showElevate.value = true
    } else {
      ElMessage.error(err.message || '加载失败')
    }
  } finally {
    loading.value = false
  }
}

async function doElevate() {
  elevating.value = true
  try {
    const body: any = { method: elevateMethod.value }
    if (elevateMethod.value === 'totp') {
      body.code = elevateCode.value
    } else if (elevateMethod.value === 'password') {
      body.password = elevatePassword.value
    } else if (elevateMethod.value === 'passkey') {
      const options = await request('/auth/passkey/elevation/options', { method: 'POST' })
      const credential = await loginWithPasskey(options)
      body.passkey_credential = credential
    }
    const data = await request('/auth/admin/upgrade', {
      method: 'POST',
      body: JSON.stringify(body),
    })
    const newToken = typeof data.token === 'string' ? data.token : data.token?.token
    if (newToken) {
      auth.token = newToken
      auth.role = 'admin'
      sessionStorage.setItem('jwt', newToken)
    }
    showElevate.value = false
    elevatePassword.value = ''
    elevateCode.value = ''
    ElMessage.success('提权成功')
    if (pendingAction) {
      await pendingAction()
      pendingAction = null
    }
  } catch (err: any) {
    ElMessage.error('提权失败: ' + (err.message || '密码错误'))
  } finally {
    elevating.value = false
  }
}

async function generateRecovery(userId: number) {
  try {
    const resp = await request(`/admin/users/${userId}/recovery-key`, { method: 'POST' })
    recoveryKey.value = resp.recovery_key
    showRecovery.value = true
  } catch (err: any) {
    if (err.message?.includes('Elevated')) {
      pendingAction = () => generateRecovery(userId)
      showElevate.value = true
    } else {
      ElMessage.error(err.message || '生成失败')
    }
  }
}

function copyKey() {
  navigator.clipboard.writeText(recoveryKey.value).then(() => ElMessage.success('已复制'))
}
</script>
