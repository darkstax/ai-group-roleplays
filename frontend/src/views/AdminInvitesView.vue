<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">邀请码管理</h2>
      <el-button type="primary" @click="showGenerate = true">生成邀请码</el-button>
    </div>

    <el-table :data="invites" stripe v-loading="loading">
      <el-table-column prop="code" label="邀请码" width="220">
        <template #default="{ row }">
          <el-text class="cursor-pointer" @click="copyCode(row.code)">{{ row.code }}</el-text>
          <el-icon class="ml-1 cursor-pointer" @click="copyCode(row.code)"><CopyDocument /></el-icon>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="statusType(row)" disable-transitions>{{ statusLabel(row) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="used_by_name" label="使用者" width="160">
        <template #default="{ row }">{{ row.used_by_name || '--' }}</template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="200">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column prop="expires_at" label="过期时间" width="200">
        <template #default="{ row }">{{ formatTime(row.expires_at) }}</template>
      </el-table-column>
    </el-table>

    <!-- Generate dialog -->
    <el-dialog v-model="showGenerate" title="生成邀请码" width="420">
      <el-form label-width="80px">
        <el-form-item label="有效期">
          <el-select v-model="expiresInDays" style="width: 100%">
            <el-option :value="1" label="1 天" />
            <el-option :value="7" label="7 天" />
            <el-option :value="14" label="14 天" />
            <el-option :value="30" label="30 天" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGenerate = false">取消</el-button>
        <el-button type="primary" :loading="generating" @click="generateCode">生成</el-button>
      </template>
    </el-dialog>

    <!-- Show generated code -->
    <el-dialog v-model="showCode" title="邀请码已生成" width="420">
      <div class="text-center py-4">
        <p class="mb-3 text-sm" style="color: var(--theme-text-muted)">请复制以下邀请码并发送给目标用户：</p>
        <div class="flex items-center justify-center gap-2">
          <el-text size="large" tag="b" class="text-lg tracking-wider">{{ generatedCode }}</el-text>
          <el-button size="small" @click="copyCode(generatedCode)">复制</el-button>
        </div>
      </div>
      <template #footer>
        <el-button type="primary" @click="showCode = false">完成</el-button>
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
import { CopyDocument } from '@element-plus/icons-vue'

const { request } = useApi()
const auth = useAuthStore()

const invites = ref<any[]>([])
const loading = ref(false)
const showGenerate = ref(false)
const showCode = ref(false)
const generating = ref(false)
const expiresInDays = ref(7)
const generatedCode = ref('')

const showElevate = ref(false)
const elevatePassword = ref('')
const elevateCode = ref('')
const elevating = ref(false)
let pendingAction: (() => Promise<void>) | null = null

const elevateMethod = ref(getAuthMethod() === 'totp' ? 'password' : 'totp')
const loginMethod = computed(() => getAuthMethod())
const loginMethodLabel = computed(() => loginMethod.value === 'password' ? '密码' : loginMethod.value === 'totp' ? 'TOTP 验证码' : 'Passkey')

onMounted(() => fetchData())

async function fetchData() {
  loading.value = true
  try {
    invites.value = await request('/admin/invites')
  } catch (err: any) {
    if (err.message?.includes('Elevated')) {
      pendingAction = fetchData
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

async function generateCode() {
  generating.value = true
  try {
    const resp = await request('/admin/invites', {
      method: 'POST',
      body: JSON.stringify({ expires_in_days: expiresInDays.value }),
    })
    generatedCode.value = resp.code
    showGenerate.value = false
    showCode.value = true
    fetchData()
  } catch (err: any) {
    if (err.message?.includes('Elevated')) {
      pendingAction = generateCode
      showGenerate.value = false
      showElevate.value = true
    } else {
      ElMessage.error(err.message || '生成失败')
    }
  } finally {
    generating.value = false
  }
}

function copyCode(code: string) {
  navigator.clipboard.writeText(code).then(() => ElMessage.success('已复制'))
}

function isExpired(row: any) { return !!row.expires_at && new Date(row.expires_at) < new Date() }
function statusType(row: any) { if (row.is_used) return 'info'; if (isExpired(row)) return 'danger'; return 'success' }
function statusLabel(row: any) { if (row.is_used) return '已使用'; if (isExpired(row)) return '已过期'; return '有效' }
function formatTime(iso: string) { return iso ? new Date(iso).toLocaleString('zh-CN') : '--' }
</script>
