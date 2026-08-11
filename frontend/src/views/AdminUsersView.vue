<template>
  <div>
    <h2 class="text-xl font-bold mb-4">用户管理</h2>

    <!-- Desktop table -->
    <el-table v-if="!isMobile" :data="users" stripe v-loading="loading">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" min-width="120" />
      <el-table-column label="角色" min-width="80">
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
      <el-table-column prop="created_at" label="注册时间" min-width="160">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
      </el-table-column>
      <el-table-column label="操作" min-width="160">
        <template #default="{ row }">
          <el-button size="small" @click="generateRecovery(row.id)">生成恢复密钥</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Mobile card list -->
    <div v-else class="mobile-cards" v-loading="loading">
      <div v-for="user in users" :key="user.id" class="mobile-card">
        <div class="mobile-card-body">
          <div>
            <div class="font-semibold">{{ user.username }}</div>
            <div class="mt-1">
              <el-tag :type="user.role === 'admin' ? 'danger' : 'primary'" size="small">{{ user.role }}</el-tag>
              <el-icon v-if="user.totp_enabled" class="ml-2" color="#67c23a" :size="14"><CircleCheckFilled /></el-icon>
            </div>
            <div class="text-xs mt-1" style="color:var(--theme-text-muted)">
              {{ new Date(user.created_at).toLocaleString('zh-CN') }}
            </div>
          </div>
        </div>
        <div class="mobile-card-actions">
          <el-button size="small" @click="generateRecovery(user.id)">恢复密钥</el-button>
        </div>
      </div>
      <el-empty v-if="users.length === 0" description="暂无用户" />
    </div>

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

    <AdminElevationDialog v-model="showElevate" @elevated="handleElevated" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useResponsive } from '../composables/useResponsive'
import AdminElevationDialog from '../components/AdminElevationDialog.vue'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, CircleClose } from '@element-plus/icons-vue'

const { request } = useApi()
const { isMobile } = useResponsive()

const users = ref<any[]>([])
const loading = ref(false)
const showRecovery = ref(false)
const recoveryKey = ref('')

const showElevate = ref(false)
let pendingAction: (() => Promise<void>) | null = null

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

async function handleElevated() {
  const action = pendingAction
  pendingAction = null
  if (action) await action()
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

<style scoped>
.mobile-cards { display:flex; flex-direction:column; gap:8px; }
.mobile-card { background:var(--theme-card-bg); border:1px solid var(--theme-border); border-radius:8px; padding:12px; }
.mobile-card-body { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.mobile-card-actions { display:flex; gap:8px; }
</style>
