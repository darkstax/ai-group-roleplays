<template>
  <div>
    <div class="mb-4">
      <h2 class="text-xl font-bold">AI 服务商配置</h2>
      <p class="text-sm mt-1" style="color: var(--theme-text-muted)">
        管理各个 AI 服务商的 API Key，密钥会加密存储在服务端。
      </p>
    </div>

    <!-- Predefined providers -->
    <el-card v-loading="loading" class="mb-4">
      <template #header>
        <span>预设服务商</span>
      </template>
      <el-table :data="providers" stripe>
        <el-table-column prop="name" label="服务商" width="140" />
        <el-table-column prop="base_url" label="Base URL" min-width="200">
          <template #default="{ row }">
            <span class="text-xs font-mono" style="color: var(--theme-text-muted)">{{ row.base_url }}</span>
          </template>
        </el-table-column>
        <el-table-column label="支持模型" min-width="240">
          <template #default="{ row }">
            <el-tag
              v-for="model in row.models"
              :key="model.id || model"
              size="small"
              class="mr-1 mb-1"
            >
              {{ model.name || model.id || model }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="API Key" min-width="320">
          <template #default="{ row }">
            <el-input
              v-model="apiKeyInputs[row.id]"
              type="password"
              show-password
              placeholder="sk-..."
              size="small"
              @change="saveApiKey(row.id)"
            >
              <template #append>
                <el-button
                  :loading="savingId === row.id"
                  @click="saveApiKey(row.id)"
                >
                  保存
                </el-button>
              </template>
            </el-input>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && providers.length === 0" description="暂无预设服务商" />
    </el-card>

    <!-- Custom providers -->
    <el-card class="mb-4">
      <template #header>
        <div class="flex justify-between items-center">
          <span>自定义服务商</span>
          <el-button type="primary" size="small" @click="openAddDialog">添加服务商</el-button>
        </div>
      </template>
      <el-table :data="customProviders" stripe>
        <el-table-column prop="name" label="名称" width="140" />
        <el-table-column prop="base_url" label="Base URL" min-width="200">
          <template #default="{ row }">
            <span class="text-xs font-mono" style="color: var(--theme-text-muted)">{{ row.base_url }}</span>
          </template>
        </el-table-column>
        <el-table-column label="模型" min-width="160">
          <template #default="{ row }">
            <el-tag
              v-for="model in (row.models || [])"
              :key="model"
              size="small"
              class="mr-1 mb-1"
            >
              {{ model }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="API Key" min-width="240">
          <template #default="{ row }">
            <el-input
              v-model="apiKeyInputs[row.id]"
              type="password"
              show-password
              placeholder="sk-..."
              size="small"
              @change="saveApiKey(row.id)"
            >
              <template #append>
                <el-button
                  :loading="savingId === row.id"
                  @click="saveApiKey(row.id)"
                >
                  保存
                </el-button>
              </template>
            </el-input>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button
              type="danger"
              size="small"
              link
              @click="removeCustomProvider(row.id)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="customProviders.length === 0" description="暂无自定义服务商，点击上方按钮添加" />
    </el-card>

    <!-- Add/Edit custom provider dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑服务商' : '添加自定义服务商'"
      width="500"
    >
      <el-form label-width="80px">
        <el-form-item label="名称">
          <el-input v-model="dialogForm.name" placeholder="如：我的 OpenAI" />
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="dialogForm.base_url" placeholder="https://api.openai.com/v1" />
        </el-form-item>
        <el-form-item label="模型">
          <div class="w-full">
            <div v-for="(_, idx) in dialogForm.models" :key="idx" class="flex gap-2 mb-2">
              <el-input v-model="dialogForm.models[idx]" placeholder="模型 ID（如 gpt-4o）" size="small" class="flex-1" />
              <el-button size="small" type="danger" link @click="dialogForm.models.splice(idx, 1)">移除</el-button>
            </div>
            <el-button size="small" @click="dialogForm.models.push('')">添加模型</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveCustomProvider">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { ElMessage, ElMessageBox } from 'element-plus'

interface Provider {
  id: string
  name: string
  base_url: string
  models: any[]
}

interface CustomProvider {
  id: string
  name: string
  base_url: string
  models: string[]
}

const { request } = useApi()
const crypto = useCryptoStore()

const providers = ref<Provider[]>([])
const customProviders = ref<CustomProvider[]>([])
const apiKeyInputs = reactive<Record<string, string>>({})
const loading = ref(true)
const savingId = ref<string | null>(null)

// Dialog state
const dialogVisible = ref(false)
const editingId = ref<string | null>(null)
const dialogForm = reactive({
  name: '',
  base_url: '',
  models: [''] as string[],
})

onMounted(async () => {
  try {
    const [providersRes, blob] = await Promise.all([
      request('/providers'),
      crypto.tryRestore(),
    ])

    providers.value = providersRes.providers ?? []

    // Pre-fill existing API keys
    if (blob?.api_keys) {
      for (const [id, key] of Object.entries(blob.api_keys as Record<string, string>)) {
        apiKeyInputs[id] = key
      }
    }

    // Load custom providers
    if (blob?.custom_providers) {
      customProviders.value = blob.custom_providers
    }
  } catch (e: any) {
    ElMessage.error('加载失败：' + e.message)
  } finally {
    loading.value = false
  }
})

function openAddDialog() {
  editingId.value = null
  dialogForm.name = ''
  dialogForm.base_url = ''
  dialogForm.models = ['']
  dialogVisible.value = true
}

function saveCustomProvider() {
  if (!dialogForm.name.trim()) {
    ElMessage.warning('请输入服务商名称')
    return
  }
  if (!dialogForm.base_url.trim()) {
    ElMessage.warning('请输入 Base URL')
    return
  }

  const validModels = dialogForm.models.filter(m => m.trim())
  if (validModels.length === 0) {
    ElMessage.warning('请至少添加一个模型')
    return
  }

  if (editingId.value) {
    // Edit existing
    const idx = customProviders.value.findIndex(p => p.id === editingId.value)
    if (idx >= 0) {
      customProviders.value[idx] = {
        ...customProviders.value[idx],
        name: dialogForm.name.trim(),
        base_url: dialogForm.base_url.trim(),
        models: validModels,
      }
    }
  } else {
    // Add new
    const id = 'custom-' + Date.now()
    customProviders.value.push({
      id,
      name: dialogForm.name.trim(),
      base_url: dialogForm.base_url.trim(),
      models: validModels,
    })
  }

  persistCustomProviders()
  dialogVisible.value = false
}

async function removeCustomProvider(id: string) {
  try {
    await ElMessageBox.confirm('确定删除此自定义服务商？', '确认')
  } catch {
    return
  }
  customProviders.value = customProviders.value.filter(p => p.id !== id)
  delete apiKeyInputs[id]
  persistCustomProviders()
}

async function saveApiKey(providerId: string) {
  savingId.value = providerId
  try {
    const blob = await crypto.tryRestore()
    if (!blob) {
      ElMessage.error('无法读取加密数据，请重新登录')
      return
    }

    const updatedBlob = {
      ...blob,
      api_keys: {
        ...(blob.api_keys ?? {}),
        [providerId]: apiKeyInputs[providerId] || '',
      },
    }

    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) {
      ElMessage.error('salt 数据丢失，请重新登录')
      return
    }

    await request('/users/me/blob', {
      method: 'PUT',
      body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }),
    })

    ElMessage.success(`${providerId} API Key 已保存`)
  } catch (e: any) {
    ElMessage.error('保存失败：' + e.message)
  } finally {
    savingId.value = null
  }
}

async function persistCustomProviders() {
  try {
    const blob = await crypto.tryRestore()
    if (!blob) {
      ElMessage.error('无法读取加密数据，请重新登录')
      return
    }

    const updatedBlob = {
      ...blob,
      custom_providers: customProviders.value,
    }

    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) {
      ElMessage.error('salt 数据丢失，请重新登录')
      return
    }

    await request('/users/me/blob', {
      method: 'PUT',
      body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }),
    })
  } catch (e: any) {
    ElMessage.error('保存失败：' + e.message)
  }
}
</script>
