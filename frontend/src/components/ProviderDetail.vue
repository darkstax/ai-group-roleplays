<template>
  <div class="provider-detail" v-if="provider">
    <div class="detail-section">
      <label class="detail-label">{{ provider.id.startsWith('custom-') ? '名称' : '服务商' }}</label>
      <el-input v-if="provider.id.startsWith('custom-')" v-model="localName" />
      <h3 v-else class="text-lg font-bold">{{ provider.name }} <el-tag size="small" type="primary">预设</el-tag></h3>
    </div>

    <div class="detail-section">
      <label class="detail-label">Base URL</label>
      <el-input v-model="localBaseUrl" />
    </div>

    <div class="detail-section">
      <label class="detail-label">API Key</label>
      <el-input v-model="localApiKey" type="password" show-password placeholder="sk-..." @blur="onApiKeyBlur" />
      <el-button type="primary" size="small" class="mt-2" :loading="saving" @click="saveKey">
        保存 API Key
      </el-button>
    </div>

    <div class="detail-section">
      <div class="flex items-center justify-between mb-2">
        <label class="detail-label">模型列表</label>
        <el-button size="small" :loading="fetchingModels" @click="fetchModels">
          从 API 获取
        </el-button>
      </div>

      <div v-if="modelFetchError" class="text-xs mb-2" style="color: var(--theme-danger)">
        {{ modelFetchError }}
      </div>

      <div class="model-list">
        <el-checkbox
          v-for="m in mergedModels"
          :key="m.id"
          v-model="selectedModels"
          :label="m.id"
          :value="m.id"
          size="small"
        >
          <span>{{ m.id }}</span>
          <el-tag size="small" :type="m.source === 'api' ? 'success' : 'info'" class="ml-1">
            {{ m.source === 'api' ? 'API' : '手动' }}
          </el-tag>
        </el-checkbox>
      </div>

      <div class="flex gap-2 mt-2">
        <el-input v-model="newModelId" size="small" placeholder="手动添加模型 ID" @keydown.enter="addManualModel" />
        <el-button size="small" @click="addManualModel" :disabled="!newModelId.trim()">添加</el-button>
      </div>
    </div>

    <div class="detail-section" v-if="provider.id.startsWith('custom-')">
      <el-button type="danger" @click="$emit('delete')">删除此服务商</el-button>
    </div>
  </div>
  <div v-else class="provider-empty">
    <el-empty description="选择一个服务商" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useApi } from '../composables/useApi'

interface Provider {
  id: string
  name: string
  base_url: string
  models: any[]
  type?: 'predefined' | 'custom'
}

const props = defineProps<{
  provider: Provider | null
  apiKey: string
}>()

const emit = defineEmits<{
  save: [apiKey: string]
  delete: []
  'update:models': [models: string[]]
}>()

const { request } = useApi()

const localName = ref('')
const localBaseUrl = ref('')
const localApiKey = ref('')
const saving = ref(false)
const fetchingModels = ref(false)
const modelFetchError = ref('')
const apiModels = ref<string[]>([])
const manualModels = ref<string[]>([])
const newModelId = ref('')

watch(() => props.provider, (p) => {
  if (p) {
    localName.value = p.name
    localBaseUrl.value = p.base_url
    localApiKey.value = props.apiKey || ''
    apiModels.value = []
    manualModels.value = (p.models || []).map((m: any) => typeof m === 'string' ? m : m.id || m.name || '').filter(Boolean)
    newModelId.value = ''
    modelFetchError.value = ''
  }
}, { immediate: true })

const mergedModels = computed(() => {
  const seen = new Set<string>()
  const result: { id: string; source: 'api' | 'manual' }[] = []
  for (const id of apiModels.value) {
    if (!seen.has(id)) { seen.add(id); result.push({ id, source: 'api' }) }
  }
  for (const id of manualModels.value) {
    if (!seen.has(id)) { seen.add(id); result.push({ id, source: 'manual' }) }
  }
  return result
})

const selectedModels = computed({
  get: () => manualModels.value.filter(m => m),
  set: (vals: string[]) => {
    manualModels.value = vals
    emit('update:models', vals)
  },
})

function addManualModel() {
  const id = newModelId.value.trim()
  if (!id) return
  if (!manualModels.value.includes(id)) {
    manualModels.value.push(id)
  }
  newModelId.value = ''
  emit('update:models', [...manualModels.value])
}

async function saveKey() {
  saving.value = true
  try {
    emit('save', localApiKey.value)
    // give parent time to persist, then attempt model fetch
    await new Promise(r => setTimeout(r, 300))
  } finally {
    saving.value = false
  }
  // Auto-fetch models after save if no models loaded yet
  if (mergedModels.value.length === 0 && localBaseUrl.value && localApiKey.value) {
    await fetchModelsInternal()
  }
}

async function onApiKeyBlur() {
  if (!localApiKey.value) return
  // Save on blur if changed
  if (localApiKey.value !== props.apiKey) {
    emit('save', localApiKey.value)
  }
  // Auto-fetch models on blur if both URL and key are present
  if (localBaseUrl.value && localApiKey.value) {
    await fetchModelsInternal()
  }
}

async function fetchModelsInternal() {
  fetchingModels.value = true
  modelFetchError.value = ''
  try {
    const resp = await request('/providers/models', {
      method: 'POST',
      body: JSON.stringify({ base_url: localBaseUrl.value, api_key: localApiKey.value }),
    })
    apiModels.value = resp.models || []
    const current = new Set(manualModels.value)
    for (const m of apiModels.value) {
      if (!current.has(m)) manualModels.value.push(m)
    }
    emit('update:models', [...manualModels.value])
    ElMessage.success(`获取到 ${apiModels.value.length} 个模型`)
  } catch (e: any) {
    modelFetchError.value = e.message || '获取失败'
  } finally {
    fetchingModels.value = false
  }
}

async function fetchModels() {
  if (!localBaseUrl.value || !localApiKey.value) {
    modelFetchError.value = '请先填写 Base URL 和 API Key'
    return
  }
  await fetchModelsInternal()
}
</script>

<style scoped>
.provider-detail { padding: 8px; }
.detail-section { margin-bottom: 20px; }
.detail-label {
  display: block;
  font-size: 12px;
  color: var(--theme-text-muted);
  margin-bottom: 4px;
}
.model-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 240px;
  overflow-y: auto;
  padding: 8px;
  background: var(--theme-input-bg);
  border: 1px solid var(--theme-border);
  border-radius: 6px;
}
.provider-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}
</style>
