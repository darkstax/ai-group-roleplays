<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">用户管理</h2>
    </div>

    <el-alert
      v-if="authError"
      title="需要提权认证"
      description="当前账号没有管理员权限，无法访问此页面。请联系超级管理员获取权限。"
      type="error"
      show-icon
      :closable="false"
      class="mb-4"
    />

    <el-table v-else :data="users" stripe v-loading="loading">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="username" label="用户名" width="180" />
      <el-table-column label="角色" width="120">
        <template #default="{ row }">
          <el-tag :type="row.role === 'admin' ? 'danger' : 'info'" disable-transitions>
            {{ row.role === 'admin' ? '管理员' : '普通用户' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="TOTP" width="90" align="center">
        <template #default="{ row }">
          <el-icon v-if="row.totp_enabled" color="#67c23a" :size="18">
            <CircleCheckFilled />
          </el-icon>
          <el-icon v-else color="#c0c4cc" :size="18">
            <CircleClose />
          </el-icon>
        </template>
      </el-table-column>
      <el-table-column label="Passkey" width="90" align="center">
        <template #default="{ row }">
          <el-icon v-if="row.passkey_enabled" color="#67c23a" :size="18">
            <CircleCheckFilled />
          </el-icon>
          <el-icon v-else color="#c0c4cc" :size="18">
            <CircleClose />
          </el-icon>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="注册时间" width="200">
        <template #default="{ row }">
          {{ formatTime(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button size="small" type="warning" @click="requestRecoveryKey(row.id, row.username)">
            生成恢复密钥
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Recovery key dialog -->
    <el-dialog v-model="showRecoveryKey" title="恢复密钥已生成" width="480">
      <div class="py-2">
        <p class="mb-2 text-sm text-gray-500">为用户 <b>{{ recoveryTargetName }}</b> 生成的恢复密钥：</p>
        <div class="flex items-center gap-2 bg-gray-50 rounded p-3 mb-3">
          <el-text size="large" tag="b" class="text-base tracking-wider break-all flex-1">
            {{ recoveryKey }}
          </el-text>
          <el-button size="small" @click="copyKey">复制</el-button>
        </div>
        <el-alert
          title="请立即保存此密钥"
          description="恢复密钥仅显示一次，关闭后无法再次查看。请将其安全地发送给对应用户。"
          type="warning"
          show-icon
          :closable="false"
        />
        <p v-if="recoveryNote" class="mt-2 text-xs text-gray-400">{{ recoveryNote }}</p>
      </div>
      <template #footer>
        <el-button type="primary" @click="showRecoveryKey = false">完成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, CircleClose } from '@element-plus/icons-vue'

interface User {
  id: number
  username: string
  role: string
  totp_enabled: boolean
  passkey_enabled: boolean
  created_at: string
}

const { request } = useApi()

const users = ref<User[]>([])
const loading = ref(false)
const authError = ref(false)
const showRecoveryKey = ref(false)
const recoveryKey = ref('')
const recoveryNote = ref('')
const recoveryTargetName = ref('')

onMounted(fetchUsers)

async function fetchUsers() {
  loading.value = true
  authError.value = false
  try {
    users.value = await request('/admin/users')
  } catch (err: any) {
    if (err.message?.includes('403') || err.message?.toLowerCase().includes('forbidden')) {
      authError.value = true
    } else {
      ElMessage.error(err.message || '加载用户列表失败')
    }
  } finally {
    loading.value = false
  }
}

async function requestRecoveryKey(userId: number, username: string) {
  try {
    const resp = await request(`/admin/users/${userId}/recovery-key`, {
      method: 'POST',
    })
    recoveryKey.value = resp.recovery_key
    recoveryNote.value = resp.note || ''
    recoveryTargetName.value = username
    showRecoveryKey.value = true
  } catch (err: any) {
    if (err.message?.includes('403') || err.message?.toLowerCase().includes('forbidden')) {
      authError.value = true
    } else {
      ElMessage.error(err.message || '生成恢复密钥失败')
    }
  }
}

function copyKey() {
  navigator.clipboard.writeText(recoveryKey.value).then(() => {
    ElMessage.success('已复制到剪贴板')
  })
}

function formatTime(iso: string): string {
  if (!iso) return '--'
  return new Date(iso).toLocaleString('zh-CN')
}
</script>
