<template>
  <div class="room-settings">
    <div class="header">
      <el-button @click="router.push('/rooms')" :icon="ArrowLeft">返回房间列表</el-button>
      <h2>房间设置</h2>
    </div>

    <el-form
      v-if="!loading"
      :model="form"
      label-width="120px"
      label-position="top"
      class="settings-form"
    >
      <!-- 基础设置 -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>基础设置</span></template>
        <el-form-item label="房间名称">
          <el-input v-model="form.name" placeholder="输入房间名称" />
        </el-form-item>
      </el-card>

      <!-- 角色设置（多选 + 接力顺序） -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>角色设置（接力顺序）</span></template>

        <el-form-item label="选择角色卡（可多选）">
          <el-select
            v-model="config.character_ids"
            placeholder="选择角色卡"
            multiple
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="char in characters"
              :key="char.id"
              :label="char.name"
              :value="char.id"
              :disabled="!char.allow_relay"
            >
              <div class="world-book-option">
                <span>{{ char.name }}</span>
                <span class="description">
                  {{ char.allow_relay ? '已允许用于房间接力' : '未允许复用，需先到角色卡管理中开启' }}
                </span>
              </div>
            </el-option>
          </el-select>
          <div class="form-tip">
            角色卡内容在素材库中明文去重保存；只有开启“允许用于房间接力”的角色卡才会被接力读取并发送给模型供应商。
          </div>
        </el-form-item>

        <!-- 接力顺序拖拽排序 -->
        <div v-if="selectedCharacters.length > 1" class="relay-order-section">
          <div class="relay-label">接力发言顺序（拖拽或点击箭头调整）</div>
          <div class="relay-list">
            <div v-for="(char, idx) in selectedCharacters" :key="char.id" class="relay-item">
              <span class="relay-num">{{ idx + 1 }}</span>

              <!-- Avatar -->
              <div class="relay-avatar" v-if="getCharacterField(char, 'avatar_url')">
                <img :src="getCharacterField(char, 'avatar_url')" :alt="char.name" />
              </div>
              <div class="relay-avatar relay-avatar-fallback" v-else>
                {{ char.name.charAt(0) }}
              </div>

              <!-- Name + model info -->
              <div class="relay-info">
                <span class="relay-name">{{ char.name }}</span>
                <span class="relay-meta">
                  <span class="relay-model">
                    {{ getCharacterField(char, 'model') || '跟随房间默认' }}
                  </span>
                  <span class="relay-temp" v-if="getCharacterField(char, 'temperature') != null">
                    T={{ getCharacterField(char, 'temperature') }}
                  </span>
                </span>
              </div>

              <!-- Settings toggle -->
              <el-button
                size="small"
                :icon="Setting"
                :type="expandedCharIds.has(char.id) ? 'primary' : 'default'"
                @click="toggleExpand(char.id)"
                link
              />

              <!-- Arrow buttons -->
              <div class="relay-actions">
                <el-button
                  size="small"
                  :icon="Top"
                  :disabled="idx === 0"
                  @click="moveRelay(idx, -1)"
                />
                <el-button
                  size="small"
                  :icon="Bottom"
                  :disabled="idx === selectedCharacters.length - 1"
                  @click="moveRelay(idx, 1)"
                />
              </div>
            </div>

            <!-- Expanded settings panels (rendered outside the v-for for cleanliness) -->
            <template v-for="char in selectedCharacters" :key="'panel-' + char.id">
              <div v-if="expandedCharIds.has(char.id)" class="relay-settings-panel">
                <div class="relay-settings-inner">
                  <el-form-item label="模型覆盖" class="relay-setting-item">
                    <el-select
                      :model-value="getCharacterField(char, 'model') || ''"
                      @update:model-value="setCharacterField(char, 'model', $event || undefined)"
                      placeholder="跟随房间默认"
                      size="small"
                      filterable
                      allow-create
                      clearable
                      style="width:100%"
                    >
                      <el-option v-for="m in allModelsGlobal" :key="m" :label="m" :value="m" />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="Temperature" class="relay-setting-item">
                    <div class="temp-slider-row">
                      <el-slider
                        :model-value="getCharacterField(char, 'temperature') ?? 1.0"
                        @update:model-value="setCharacterField(char, 'temperature', $event)"
                        :min="0"
                        :max="2"
                        :step="0.1"
                        show-input
                        input-size="small"
                        style="flex: 1"
                      />
                    </div>
                  </el-form-item>
                </div>
              </div>
            </template>
          </div>
        </div>
        <div v-else-if="selectedCharacters.length === 1" class="form-tip">
          单角色模式：AI 将以该角色身份回复
        </div>
      </el-card>

      <!-- 世界观设置 -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>世界观设置</span></template>
        <el-form-item label="绑定世界书">
          <el-select
            v-model="config.world_book_ids"
            placeholder="选择世界书（可多选）"
            multiple
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="book in worldBooks"
              :key="book.id"
              :label="book.name"
              :value="book.id"
              :disabled="!book.allow_relay"
            >
              <div class="world-book-option">
                <span>{{ book.name }}</span>
                <span class="description">
                  <template v-if="book.allow_relay">{{ book.description || '已允许用于房间接力' }}</template>
                  <template v-else>未允许复用，需先到世界书管理中开启</template>
                </span>
              </div>
            </el-option>
          </el-select>
          <div class="form-tip">
            世界书条目在素材库中明文去重保存；只有开启“允许用于房间接力”的世界书才会被接力匹配并发送给模型供应商。
          </div>
        </el-form-item>
      </el-card>

      <!-- 系统提示词 -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>系统提示词</span></template>
        <el-form-item label="系统提示词">
          <el-input
            v-model="config.system_prompt"
            type="textarea"
            :rows="8"
            placeholder="输入系统提示词..."
          />
          <div class="form-tip">
            当未选择角色卡时，此提示词将作为主要指令；选择角色卡后，此提示词将作为补充指令
          </div>
        </el-form-item>
      </el-card>

      <!-- 接力设置 -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>接力设置</span></template>
        <el-form-item label="自动接力">
          <el-switch v-model="config.auto_relay" />
          <div class="form-tip">开启后，用户发消息时 AI 将自动按照接力顺序轮流发言</div>
        </el-form-item>
        <el-form-item label="历史记录深度">
          <el-input-number v-model="config.history_depth" :min="1" :max="20" controls-position="right" />
          <div class="form-tip">发送给 AI 的历史消息数量（1-20）</div>
        </el-form-item>
        <el-form-item label="供应商">
          <el-select v-model="config.provider_id" style="width:100%" filterable placeholder="选择服务商">
            <el-option v-for="p in allProviders" :key="p.id" :value="p.id" :label="p.name" />
          </el-select>
          <div class="form-tip">选择 AI 模型服务商（需先在「提供商」页面配置 API Key）</div>
        </el-form-item>
        <el-form-item label="AI 模型">
          <el-select v-model="config.model" style="width:100%" filterable allow-create clearable placeholder="deepseek-chat">
            <el-option v-for="m in allModels" :key="m" :label="m" :value="m" />
          </el-select>
          <div class="form-tip">所有角色共用的模型（可在角色卡中单独指定覆盖）</div>
        </el-form-item>
      </el-card>

      <!-- 思维模式 -->
      <el-card class="setting-card" shadow="never">
        <template #header><span>思维模式</span></template>
        <el-form-item label="启用思维模式">
          <el-switch v-model="config.thinking" />
        </el-form-item>
        <el-form-item label="思维强度">
          <el-select v-model="config.thinking_budget" style="width: 100%">
            <el-option v-for="opt in thinkingOptions" :key="opt.value" :value="opt.value" :label="opt.label" />
          </el-select>
        </el-form-item>
        <div class="form-tip">
          <template v-if="isDeepseekV4">DeepSeek R1/V4：中=high，高=max</template>
          <template v-else>需要推理模型支持（如 DeepSeek R1、Claude 等）</template>
        </div>
      </el-card>

      <!-- 保存按钮 -->
      <div class="actions">
        <el-button type="primary" size="large" :loading="saving" @click="handleSave">
          保存设置
        </el-button>
      </div>
    </el-form>

    <div v-else class="loading-container">
      <el-icon class="is-loading" :size="48"><Loading /></el-icon>
      <p>正在加载房间设置...</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Loading, Top, Bottom, Setting } from '@element-plus/icons-vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'

interface Character {
  id: number
  name: string
  model?: string
  temperature?: number
  avatar_url?: string
  allow_relay?: boolean | number
  created_at: string
}
interface WorldBook { id: number; name: string; description: string; allow_relay?: boolean | number }

interface RoomConfig {
  system_prompt: string
  characters: any[]
  relay_order: number[]
  history_depth: number
  auto_relay: boolean
  character_ids: number[]
  world_book_ids: number[]
  provider_id: string
  model: string
  thinking: boolean
  thinking_budget: number
}

const router = useRouter()
const route = useRoute()
const { request } = useApi()
const crypto = useCryptoStore()

const roomId = route.params.id as string
const loading = ref(true)
const saving = ref(false)
const characters = ref<Character[]>([])
const worldBooks = ref<WorldBook[]>([])
const allProviders = ref<{id:string; name:string; models:string[]}[]>([])
// Room-level models: filtered by selected provider
const allModels = computed(() => {
  const provider = allProviders.value.find(p => p.id === config.provider_id)
  return provider?.models ?? []
})
// All models across all providers (for character-level override)
const allModelsGlobal = computed(() => {
  const set = new Set<string>()
  for (const p of allProviders.value) {
    for (const m of p.models ?? []) set.add(m)
  }
  return [...set].sort()
})

const form = reactive({ name: '' })

const config = reactive<RoomConfig>({
  system_prompt: '',
  characters: [],
  relay_order: [],
  history_depth: 4,
  auto_relay: true,
  character_ids: [],
  world_book_ids: [],
  provider_id: 'deepseek',
  model: 'deepseek-chat',
  thinking: false,
  thinking_budget: 4096
})

const isDeepseekV4 = computed(() => config.model.includes('deepseek-v4'))
const thinkingOptions = computed(() => {
  if (isDeepseekV4.value) {
    return [
      { value: 4096, label: '中' },
      { value: 16384, label: '高' },
    ]
  }
  return [
    { value: 1024, label: '低' },
    { value: 4096, label: '中' },
    { value: 8192, label: '高' },
  ]
})

// Track which character settings panels are expanded
const expandedCharIds = ref<Set<number>>(new Set())

function toggleExpand(charId: number) {
  const next = new Set(expandedCharIds.value)
  if (next.has(charId)) {
    next.delete(charId)
  } else {
    next.add(charId)
  }
  expandedCharIds.value = next
}

/**
 * Get a field (model, temperature, avatar_url) from the character object.
 * Characters may come from the API with these fields directly, or they may
 * be stored inside config.characters[].
 */
function getCharacterField(char: Character, field: 'model' | 'temperature' | 'avatar_url'): any {
  // First check if the character object from the API already has it
  if ((char as any)[field] != null && (char as any)[field] !== '') return (char as any)[field]
  // Fallback: check config.characters (saved overrides)
  const saved = config.characters.find((c: any) => String(c.id) === String(char.id))
  if (saved && saved[field] != null && saved[field] !== '') return saved[field]
  return undefined
}

function setCharacterField(char: Character, field: 'model' | 'temperature', value: any) {
  // Ensure config.characters has an entry for this character
  let entry = config.characters.find((c: any) => String(c.id) === String(char.id))
  if (!entry) {
    entry = { id: char.id, name: char.name }
    config.characters.push(entry)
  }
  if (field === 'model') {
    entry.model = value || undefined
  } else {
    entry.temperature = value
  }
}

// 按 relay_order 排序后的已选角色
const selectedCharacters = computed(() => {
  const idSet = new Set(config.character_ids.map(String))
  const order = config.relay_order.length > 0 ? config.relay_order : config.character_ids
  const ordered: Character[] = []
  for (const id of order) {
    const char = characters.value.find(c => String(c.id) === String(id))
    if (char && idSet.has(String(char.id))) ordered.push(char)
  }
  // 补充未在 order 中的角色
  for (const char of characters.value) {
    if (idSet.has(String(char.id)) && !ordered.find(c => c.id === char.id)) {
      ordered.push(char)
    }
  }
  return ordered
})

function moveRelay(idx: number, dir: number) {
  const ids = selectedCharacters.value.map(c => c.id)
  const newIdx = idx + dir
  if (newIdx < 0 || newIdx >= ids.length) return
  ;[ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]]
  config.relay_order = [...ids]
}

async function loadRoom() {
  try {
    const room = await request(`/rooms/${roomId}`)
    form.name = room.name
    if (room.encrypted_config && room.config_iv && crypto.derivedKey) {
      const decrypted = await crypto.decrypt(room.encrypted_config, room.config_iv, crypto.derivedKey)
      const parsed = JSON.parse(decrypted)
      Object.assign(config, {
        system_prompt: parsed.system_prompt || '',
        characters: parsed.characters || [],
        relay_order: parsed.relay_order || [],
        history_depth: parsed.history_depth ?? 4,
        auto_relay: parsed.auto_relay ?? true,
        character_ids: parsed.character_ids || [],
        world_book_ids: parsed.world_book_ids || [],
        provider_id: parsed.provider_id || 'deepseek',
        model: parsed.model || 'deepseek-chat',
        thinking: parsed.thinking ?? false,
        thinking_budget: parsed.thinking_budget ?? 4096
      })
      // 兼容旧格式：如果有 character_id 单选，转为数组
      if (parsed.character_id && !parsed.character_ids) {
        config.character_ids = [parsed.character_id]
      }
    }
  } catch (error: any) {
    ElMessage.error('加载房间数据失败：' + (error.message || '未知错误'))
  }
}

async function loadCharacters() {
  try {
    characters.value = await request('/characters') as any[]
  } catch (error: any) {
    ElMessage.error('加载角色列表失败：' + (error.message || '未知错误'))
  }
}

async function loadWorldBooks() {
  try {
    worldBooks.value = await request('/worldbooks') as any[]
  } catch (error: any) {
    ElMessage.error('加载世界书列表失败：' + (error.message || '未知错误'))
  }
}

async function handleSave() {
  const blockedCharacters = characters.value.filter(c => config.character_ids.map(String).includes(String(c.id)) && !c.allow_relay)
  if (blockedCharacters.length > 0) {
    ElMessage.error(`以下角色卡未允许用于接力：${blockedCharacters.map(c => c.name).join('、')}`)
    return
  }
  const blockedWorldBooks = worldBooks.value.filter(w => config.world_book_ids.map(String).includes(String(w.id)) && !w.allow_relay)
  if (blockedWorldBooks.length > 0) {
    ElMessage.error(`以下世界书未允许用于接力：${blockedWorldBooks.map(w => w.name).join('、')}`)
    return
  }

  saving.value = true
  try {
    // 同步 relay_order
    const finalRelayOrder = selectedCharacters.value.map(c => c.id)
    config.relay_order = finalRelayOrder

    const { encrypted, iv } = await crypto.encryptData({ ...config })
    await request(`/rooms/${roomId}`, {
      method: 'PUT',
      body: JSON.stringify({ name: form.name, encrypted_config: encrypted, config_iv: iv })
    })
    ElMessage.success('房间设置已保存')
  } catch (error: any) {
    ElMessage.error('保存失败：' + (error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    const [provRes] = await Promise.all([request('/providers').catch(() => ({providers:[]})), loadCharacters(), loadWorldBooks()])
    allProviders.value = provRes.providers ?? []
    await loadRoom()
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.room-settings { max-width: 800px; margin: 0 auto; padding: 20px; }
.header { display: flex; align-items: center; gap: 20px; margin-bottom: 24px; }
.header h2 { margin: 0; color: var(--el-text-color-primary); }
.settings-form { display: flex; flex-direction: column; gap: 20px; }
.setting-card { margin-bottom: 0; }
.world-book-option { display: flex; flex-direction: column; padding: 4px 0; }
.world-book-option .description { font-size: 12px; color: var(--el-text-color-secondary); margin-top: 4px; }
.form-tip { font-size: 12px; color: var(--el-text-color-secondary); margin-top: 8px; line-height: 1.4; }
.actions { display: flex; justify-content: flex-end; padding: 20px 0; }
.loading-container { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 400px; color: var(--el-text-color-secondary); }
.loading-container p { margin-top: 16px; }

.relay-order-section { margin-top: 12px; }
.relay-label { font-size: 13px; color: var(--el-text-color-regular); margin-bottom: 8px; }
.relay-list { display: flex; flex-direction: column; gap: 6px; }
.relay-item { display: flex; align-items: center; gap: 12px; padding: 8px 12px; background: var(--el-fill-color-light); border-radius: 6px; border: 1px solid var(--el-border-color-lighter); }
.relay-num { width: 24px; height: 24px; display: flex; align-items: center; justify-content: center; background: var(--el-color-primary); color: white; border-radius: 50%; font-size: 12px; font-weight: bold; flex-shrink: 0; }
.relay-avatar { width: 36px; height: 36px; border-radius: 50%; overflow: hidden; flex-shrink: 0; }
.relay-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.relay-avatar-fallback { display: flex; align-items: center; justify-content: center; background: var(--el-color-primary-light-3); color: var(--el-color-white); font-size: 16px; font-weight: 600; }
.relay-info { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.relay-name { font-size: 14px; font-weight: 500; color: var(--el-text-color-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.relay-meta { display: flex; gap: 10px; font-size: 12px; color: var(--el-text-color-secondary); margin-top: 2px; }
.relay-model { max-width: 180px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.relay-temp { flex-shrink: 0; }
.relay-actions { display: flex; gap: 4px; }

.relay-settings-panel { background: var(--el-fill-color-blank); border: 1px solid var(--el-border-color-lighter); border-top: none; border-radius: 0 0 6px 6px; margin-top: -6px; padding: 12px 16px 4px; }
.relay-settings-inner { display: flex; gap: 16px; }
.relay-setting-item { flex: 1; margin-bottom: 12px; }
.temp-slider-row { display: flex; align-items: center; gap: 8px; width: 100%; }
</style>
