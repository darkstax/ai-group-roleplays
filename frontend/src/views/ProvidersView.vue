<template>
  <div class="providers-layout">
    <!-- Left: provider list -->
    <aside class="provider-list-panel">
      <div class="panel-header">
        <el-input v-model="searchText" size="small" placeholder="搜索服务商..." clearable />
        <el-button type="primary" size="small" @click="openAddDialog">添加</el-button>
      </div>
      <div class="provider-nav">
        <div
          v-for="p in filteredPreset"
          :key="p.id"
          class="provider-nav-item"
          :class="{ active: selectedId === p.id }"
          @click="selectProvider(p.id)"
        >
          <span>{{ p.name }}</span>
          <el-tag size="small" type="primary">预设</el-tag>
        </div>
        <div v-if="filteredCustom.length > 0" class="nav-divider">
          <span class="text-xs" style="color: var(--theme-text-muted)">自定义</span>
        </div>
        <div
          v-for="p in filteredCustom"
          :key="p.id"
          class="provider-nav-item"
          :class="{ active: selectedId === p.id }"
          @click="selectProvider(p.id)"
        >
          <span>{{ p.name }}</span>
        </div>
        <el-empty v-if="filteredPreset.length === 0 && filteredCustom.length === 0" description="无匹配服务商" />
      </div>
    </aside>

    <!-- Right: detail -->
    <main class="provider-detail-panel">
      <ProviderDetail
        :provider="selectedProvider"
        :api-key="selectedApiKey"
        @save="saveApiKey"
        @delete="deleteProvider"
        @update:models="onModelsUpdated"
      />
    </main>

    <!-- Add custom provider dialog -->
    <el-dialog v-model="dialogVisible" title="添加自定义服务商" :fullscreen="isMobile">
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
              <el-input v-model="dialogForm.models[idx]" placeholder="模型 ID" size="small" class="flex-1" />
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
import { ref, reactive, computed, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useResponsive } from '../composables/useResponsive'
import { ElMessage, ElMessageBox } from 'element-plus'
import ProviderDetail from '../components/ProviderDetail.vue'

interface ProviderData {
  id: string
  name: string
  base_url: string
  models: any[]
  type?: 'predefined' | 'custom'
}

const { request } = useApi()
const crypto = useCryptoStore()
const { isMobile } = useResponsive()

const presetProviders = ref<ProviderData[]>([])
const customProviders = ref<ProviderData[]>([])
const apiKeys = reactive<Record<string, string>>({})
const selectedId = ref<string | null>(null)
const searchText = ref('')

const dialogVisible = ref(false)
const dialogForm = reactive({ name: '', base_url: '', models: [''] })

const filteredPreset = computed(() =>
  presetProviders.value.filter(p => !searchText.value || p.name.includes(searchText.value))
)
const filteredCustom = computed(() =>
  customProviders.value.filter(p => !searchText.value || p.name.includes(searchText.value))
)

const selectedProvider = computed<ProviderData | null>(() => {
  if (!selectedId.value) return null
  return [...presetProviders.value, ...customProviders.value].find(p => p.id === selectedId.value) || null
})

const selectedApiKey = computed(() => apiKeys[selectedId.value || ''] || '')

onMounted(async () => {
  try {
    const [provRes, blob] = await Promise.all([request('/providers'), crypto.tryRestore()])
    presetProviders.value = (provRes.providers || []).map((p: any) => ({ ...p, type: 'predefined' }))
    if (blob?.api_keys) {
      for (const [id, key] of Object.entries(blob.api_keys as Record<string, string>)) {
        apiKeys[id] = key
      }
    }
    if (blob?.custom_providers) {
      customProviders.value = (blob.custom_providers as any[]).map((p: any) => ({ ...p, type: 'custom' }))
    }
    if (presetProviders.value.length > 0) selectedId.value = presetProviders.value[0].id
  } catch (e: any) {
    ElMessage.error('加载失败: ' + e.message)
  }
})

function selectProvider(id: string) { selectedId.value = id }

async function saveApiKey(apiKey: string) {
  if (!selectedId.value) return
  try {
    const blob = await crypto.tryRestore()
    if (!blob) { ElMessage.error('无法读取加密数据'); return }
    const updatedBlob = { ...blob, api_keys: { ...(blob.api_keys ?? {}), [selectedId.value]: apiKey } }
    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) { ElMessage.error('salt 丢失'); return }
    await request('/users/me/blob', { method: 'PUT', body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }) })
    // 同步更新 localStorage，确保其他页面（如 ChatView）能立即读到
    localStorage.setItem('encrypted_blob', encrypted)
    localStorage.setItem('iv', iv)
    apiKeys[selectedId.value] = apiKey
    ElMessage.success('API Key 已保存')
  } catch (e: any) { ElMessage.error('保存失败: ' + e.message) }
}

async function deleteProvider() {
  if (!selectedId.value) return
  try { await ElMessageBox.confirm('确定删除此服务商？', '确认') } catch { return }
  customProviders.value = customProviders.value.filter(p => p.id !== selectedId.value)
  delete apiKeys[selectedId.value]
  selectedId.value = presetProviders.value[0]?.id || customProviders.value[0]?.id || null
  await persistCustomProviders()
}

function onModelsUpdated(models: string[]) {
  if (!selectedProvider.value || selectedProvider.value.type !== 'custom') return
  const idx = customProviders.value.findIndex(p => p.id === selectedProvider.value!.id)
  if (idx >= 0) customProviders.value[idx].models = models
  persistCustomProviders()
}

function openAddDialog() {
  dialogForm.name = ''; dialogForm.base_url = ''; dialogForm.models = ['']
  dialogVisible.value = true
}

function saveCustomProvider() {
  if (!dialogForm.name.trim()) { ElMessage.warning('请输入名称'); return }
  if (!dialogForm.base_url.trim()) { ElMessage.warning('请输入 Base URL'); return }
  const validModels = dialogForm.models.filter(m => m.trim())
  if (validModels.length === 0) { ElMessage.warning('至少添加一个模型'); return }
  const id = 'custom-' + Date.now()
  customProviders.value.push({ id, name: dialogForm.name.trim(), base_url: dialogForm.base_url.trim(), models: validModels, type: 'custom' })
  selectedId.value = id
  dialogVisible.value = false
  persistCustomProviders()
}

async function persistCustomProviders() {
  try {
    const blob = await crypto.tryRestore()
    if (!blob) return
    const updatedBlob = { ...blob, custom_providers: customProviders.value, api_keys: { ...(blob.api_keys ?? {}), ...apiKeys } }
    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) return
    await request('/users/me/blob', { method: 'PUT', body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }) })
    // 同步更新 localStorage
    localStorage.setItem('encrypted_blob', encrypted)
    localStorage.setItem('iv', iv)
  } catch {}
}
</script>

<style scoped>
.providers-layout {
  display: flex;
  height: calc(100vh - 136px);
}
.provider-list-panel {
  width: 260px;
  flex-shrink: 0;
  border-right: 1px solid var(--theme-border);
  display: flex;
  flex-direction: column;
  background: var(--theme-card-bg);
}
.panel-header {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-bottom: 1px solid var(--theme-border);
}
.provider-nav { flex: 1; overflow-y: auto; }
.provider-nav-item {
  padding: 10px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  font-size: 13px;
  color: var(--theme-text);
  border-bottom: 1px solid var(--theme-border);
  transition: background 0.15s;
}
.provider-nav-item:hover { background: var(--theme-surface-hover); }
.provider-nav-item.active {
  background: var(--theme-surface-hover);
  border-left: 3px solid var(--theme-accent);
}
.nav-divider { padding: 8px 16px 4px; }
.provider-detail-panel { flex: 1; overflow-y: auto; }

@media (max-width: 768px) {
  .providers-layout { flex-direction: column; height: auto; }
  .provider-list-panel { width: 100%; max-height: 40vh; flex-shrink: 0; }
  .provider-detail-panel { flex: none; }
}
</style>
