<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">邀请码管理</h2>
      <el-button type="primary" @click="showGenerate = true">生成邀请码</el-button>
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

    <el-table v-else :data="invites" stripe v-loading="loading">
      <el-table-column prop="code" label="邀请码" width="220">
        <template #default="{ row }">
          <el-text
            class="cursor-pointer"
            @click="copyCode(row.code)"
          >
            {{ row.code }}
          </el-text>
          <el-icon class="ml-1 cursor-pointer" @click="copyCode(row.code)">
            <CopyDocument />
          </el-icon>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="statusType(row)" disable-transitions>
            {{ statusLabel(row) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="used_by_name" label="使用者" width="160">
        <template #default="{ row }">
          {{ row.used_by_name || '--' }}
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="200">
        <template #default="{ row }">
          {{ formatTime(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column prop="expires_at" label="过期时间" width="200">
        <template #default="{ row }">
          {{ formatTime(row.expires_at) }}
        </template>
      </el-table-column>
    </el-table>

    <!-- Generate invite code dialog -->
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

    <!-- Show generated code dialog -->
    <el-dialog v-model="showCode" title="邀请码已生成" width="420">
      <div class="text-center py-4">
        <p class="mb-3 text-sm text-gray-500">请复制以下邀请码并发送给目标用户：</p>
        <div class="flex items-center justify-center gap-2">
          <el-text size="large" tag="b" class="text-lg tracking-wider">
            {{ generatedCode }}
          </el-text>
          <el-button size="small" @click="copyCode(generatedCode)">复制</el-button>
        </div>
      </div>
      <template #footer>
        <el-button type="primary" @click="showCode = false">完成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { ElMessage } from 'element-plus'
import { CopyDocument } from '@element-plus/icons-vue'

interface Invite {
  id: number
  code: string
  used_by: number | null
  used_by_name: string | null
  is_used: boolean
  created_at: string
  expires_at: string
}

const { request } = useApi()

const invites = ref<Invite[]>([])
const loading = ref(false)
const authError = ref(false)
const showGenerate = ref(false)
const showCode = ref(false)
const generating = ref(false)
const expiresInDays = ref(7)
const generatedCode = ref('')

onMounted(fetchInvites)

async function fetchInvites() {
  loading.value = true
  authError.value = false
  try {
    invites.value = await request('/admin/invites')
  } catch (err: any) {
    if (err.message?.includes('403') || err.message?.toLowerCase().includes('forbidden')) {
      authError.value = true
    } else {
      ElMessage.error(err.message || '加载邀请码列表失败')
    }
  } finally {
    loading.value = false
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
    fetchInvites()
  } catch (err: any) {
    if (err.message?.includes('403') || err.message?.toLowerCase().includes('forbidden')) {
      authError.value = true
      showGenerate.value = false
    } else {
      ElMessage.error(err.message || '生成邀请码失败')
    }
  } finally {
    generating.value = false
  }
}

function copyCode(code: string) {
  navigator.clipboard.writeText(code).then(() => {
    ElMessage.success('已复制到剪贴板')
  })
}

function isExpired(row: Invite): boolean {
  return !!row.expires_at && new Date(row.expires_at) < new Date()
}

function statusType(row: Invite): '' | 'success' | 'info' | 'warning' | 'danger' {
  if (row.is_used) return 'info'
  if (isExpired(row)) return 'danger'
  return 'success'
}

function statusLabel(row: Invite): string {
  if (row.is_used) return '已使用'
  if (isExpired(row)) return '已过期'
  return '有效'
}

function formatTime(iso: string): string {
  if (!iso) return '--'
  return new Date(iso).toLocaleString('zh-CN')
}
</script>
