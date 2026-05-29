<template>
  <div class="flex flex-col h-[calc(100vh-120px)]">
    <!-- Header -->
    <div class="flex items-center justify-between mb-4">
      <h2 class="text-xl font-bold">{{ roomName }}</h2>
      <div class="flex gap-2 items-center">
        <el-tooltip content="思维模式（需要推理模型支持）">
          <el-switch v-model="thinkingMode" active-text="思维" inactive-text="" size="small" />
        </el-tooltip>
        <el-select v-if="thinkingMode" v-model="thinkingLevel" size="small" style="width: 90px">
          <el-option v-for="opt in thinkingOptions" :key="opt.value" :value="opt.value" :label="opt.label" />
        </el-select>
        <el-button size="small" @click="$router.push(`/rooms/${roomId}/settings`)">设置</el-button>
        <el-tag :type="autoRelay ? 'success' : 'info'">{{ autoRelay ? '自动接力' : '手动模式' }}</el-tag>
      </div>
    </div>

    <!-- Chat area -->
    <div ref="chatArea" class="flex-1 overflow-y-auto p-4 bg-gray-100 rounded-lg mb-4">
      <template v-for="msg in messages" :key="msg.id || msg._key">
        <!-- User message -->
        <div v-if="msg.role === 'user'" class="flex justify-end mb-3 group">
          <div class="max-w-2xl text-right">
            <div class="text-xs text-gray-500 mb-1 flex justify-end items-center gap-2">
              <span class="hidden group-hover:inline-flex gap-1">
                <el-button size="small" :icon="Edit" circle @click="editUserMessage(msg)" :disabled="relaying" />
                <el-button size="small" :icon="Refresh" circle @click="refreshFromMessage(msg)" :disabled="relaying" />
                <el-button size="small" :icon="Delete" circle type="danger" @click="deleteFromMessage(msg)" :disabled="relaying" />
              </span>
              <span>{{ msg.speaker }}</span>
            </div>
            <div class="inline-block px-4 py-2 rounded-lg whitespace-pre-wrap text-sm bg-blue-500 text-white">
              {{ msg.content }}
            </div>
          </div>
          <div class="flex-shrink-0 ml-2">
            <div class="w-8 h-8 rounded-full bg-blue-500 flex items-center justify-center text-sm font-bold text-white">U</div>
          </div>
        </div>

        <!-- AI message -->
        <div v-else class="flex justify-start mb-3 group">
          <div class="flex-shrink-0 mr-2">
            <img v-if="getAvatar(msg.speaker)" :src="getAvatar(msg.speaker)" class="w-8 h-8 rounded-full object-cover" />
            <div v-else class="w-8 h-8 rounded-full bg-gray-300 flex items-center justify-center text-sm font-bold text-white">
              {{ msg.speaker?.charAt(0) || '?' }}
            </div>
          </div>
          <div class="max-w-2xl">
            <div class="text-xs text-gray-500 mb-1 flex items-center gap-2">
              <span>{{ msg.speaker }}</span>
              <span class="hidden group-hover:inline-flex gap-1">
                <el-button size="small" :icon="Edit" circle @click="editAiMessage(msg)" :disabled="relaying || msg._streaming" />
                <el-button size="small" :icon="Refresh" circle @click="refreshFromMessage(msg)" :disabled="relaying || msg._streaming" />
                <el-button size="small" :icon="Delete" circle type="danger" @click="deleteFromMessage(msg)" :disabled="relaying || msg._streaming" />
              </span>
            </div>
            <div class="inline-block px-4 py-2 rounded-lg whitespace-pre-wrap text-sm bg-white border">
              {{ msg.content }}<span v-if="msg._streaming" class="animate-pulse">▌</span>
            </div>
          </div>
        </div>
      </template>
      <div v-if="relayStatus" class="text-sm text-gray-500 text-center mt-2 py-2">{{ relayStatus }}</div>
    </div>

    <!-- Input -->
    <div class="flex gap-2">
      <el-input v-model="inputText" :placeholder="inputPlaceholder" @keydown="handleKeydown" :disabled="relaying" class="flex-1" />
      <el-button type="primary" @click="sendMessage" :loading="relaying">发送</el-button>
    </div>

    <!-- Edit dialog -->
    <el-dialog v-model="editDialogVisible" title="编辑消息" width="600px">
      <el-input v-model="editText" type="textarea" :rows="6" />
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useAuthStore } from '../stores/auth'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Edit, Refresh, Delete } from '@element-plus/icons-vue'

const route = useRoute()
const { request } = useApi()
const crypto = useCryptoStore()
const auth = useAuthStore()
const roomId = route.params.id as string
const roomName = ref('')
const messages = ref<any[]>([])
const inputText = ref('')
const relaying = ref(false)
const relayStatus = ref('')
const autoRelay = ref(true)
const chatArea = ref<HTMLElement>()
const thinkingMode = ref(false)
const thinkingLevel = ref(4096)
const defaultModel = ref('deepseek-chat')

// Edit state
const editDialogVisible = ref(false)
const editText = ref('')
const editTarget = ref<any>(null)

let roomConfig: any = null
let characterCardsMap: Record<string, any> = {}
let msgKeyCounter = 0
let abortController: AbortController | null = null

const isDeepseekV4 = computed(() => defaultModel.value.includes('deepseek-v4'))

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

const inputPlaceholder = computed(() => {
  const names = Object.values(characterCardsMap).map((c: any) => c.name).join('、')
  if (names) return `输入消息...（@${names.split('、')[0]} 可指定回复）`
  return '输入消息...'
})

function getAvatar(speaker: string): string {
  for (const c of Object.values(characterCardsMap) as any[]) {
    if (c.name === speaker && c.avatar_url) return c.avatar_url
  }
  return ''
}

function scrollToBottom() {
  nextTick(() => {
    if (chatArea.value) chatArea.value.scrollTop = chatArea.value.scrollHeight
  })
}

onMounted(async () => {
  if (!crypto.derivedKey) await crypto.tryRestore()
  if (!crypto.derivedKey) {
    window.location.href = '/login'
    return
  }

  const room = await request(`/rooms/${roomId}`)
  roomName.value = room.name
  roomConfig = JSON.parse(await crypto.decrypt(room.encrypted_config, room.config_iv, crypto.derivedKey!))
  autoRelay.value = roomConfig.auto_relay ?? true
  thinkingMode.value = roomConfig.thinking ?? false
  defaultModel.value = roomConfig.model || 'deepseek-chat'

  const charIds = roomConfig.character_ids || (roomConfig.character_id ? [roomConfig.character_id] : [])
  for (const cid of charIds) {
    try {
      const c = await request(`/characters/${cid}`)
      characterCardsMap[String(c.id)] = c
    } catch {}
  }

  await loadMessages()
})

async function loadMessages() {
  const msgs = await request(`/rooms/${roomId}/messages`)
  messages.value = await Promise.all(msgs.map(async (m: any) => ({
    ...m,
    _key: ++msgKeyCounter,
    content: m.iv ? await crypto.decrypt(m.content, m.iv, crypto.derivedKey!) : m.content,
  })))
  scrollToBottom()
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {
    e.preventDefault()
    sendMessage()
  }
}

async function sendMessage() {
  if (!inputText.value.trim() || relaying.value) return
  const userText = inputText.value

  const { encrypted, iv } = await crypto.encryptData(userText)
  const saved = await request(`/rooms/${roomId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content: encrypted, iv, speaker: '用户' }),
  })
  messages.value.push({ id: saved.id, role: 'user', speaker: '用户', content: userText, _key: ++msgKeyCounter })
  inputText.value = ''
  scrollToBottom()

  if (!autoRelay.value) return
  await triggerRelay()
}

// --- Edit / Delete / Refresh ---

function editUserMessage(msg: any) {
  editTarget.value = { ...msg, _editType: 'user' }
  editText.value = msg.content
  editDialogVisible.value = true
}

function editAiMessage(msg: any) {
  editTarget.value = { ...msg, _editType: 'ai' }
  editText.value = msg.content
  editDialogVisible.value = true
}

async function saveEdit() {
  if (!editTarget.value) return
  const target = editTarget.value
  const newContent = editText.value.trim()
  if (!newContent) return

  editDialogVisible.value = false

  if (target._editType === 'user') {
    // User message edited → delete from this point + re-send + relay
    try {
      await request(`/rooms/${roomId}/messages/${target.id}`, { method: 'DELETE' })
      const idx = messages.value.findIndex((m: any) => m.id === target.id)
      if (idx >= 0) messages.value.splice(idx)

      const { encrypted, iv } = await crypto.encryptData(newContent)
      const saved = await request(`/rooms/${roomId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ content: encrypted, iv, speaker: '用户' }),
      })
      messages.value.push({ id: saved.id, role: 'user', speaker: '用户', content: newContent, _key: ++msgKeyCounter })
      scrollToBottom()
      if (autoRelay.value) await triggerRelay()
    } catch (e: any) {
      ElMessage.error('编辑失败: ' + e.message)
    }
  } else {
    // AI message edited → update local only, don't re-trigger
    const idx = messages.value.findIndex((m: any) => m.id === target.id)
    if (idx >= 0) {
      messages.value[idx].content = newContent
    }
    // AI edit: update local only (no server-side update endpoint)
    ElMessage.success('已修改（仅本地，刷新页面后恢复原内容）')
  }
  editTarget.value = null
}

async function refreshFromMessage(msg: any) {
  if (relaying.value) return
  try {
    await request(`/rooms/${roomId}/messages/${msg.id}`, { method: 'DELETE' })
    const idx = messages.value.findIndex((m: any) => m.id === msg.id)
    if (idx >= 0) messages.value.splice(idx)
    await triggerRelay()
  } catch (e: any) {
    ElMessage.error('刷新失败: ' + e.message)
  }
}

async function deleteFromMessage(msg: any) {
  try {
    await ElMessageBox.confirm('将删除此消息及之后的所有消息', '确认删除', { type: 'warning' })
    await request(`/rooms/${roomId}/messages/${msg.id}`, { method: 'DELETE' })
    const idx = messages.value.findIndex((m: any) => m.id === msg.id)
    if (idx >= 0) messages.value.splice(idx)
    ElMessage.success('已删除')
  } catch {}
}

// --- Relay ---

function getThinkingBudget(): number {
  // Map thinking level to API budget
  if (isDeepseekV4.value) {
    // deepseek-v4: 中→high, 高→max
    return thinkingLevel.value  // 4096 or 16384
  }
  // other models: 低→1024, 中→4096, 高→8192
  return thinkingLevel.value
}

async function triggerRelay() {
  relaying.value = true
  relayStatus.value = '接力中...'

  abortController = new AbortController()

  try {
    const providerId = 'deepseek'
    const blobData = await crypto.tryRestore()
    const apiKey = blobData?.api_keys?.[providerId] || ''

    if (!apiKey) {
      relayStatus.value = ''
      ElMessage.warning('未配置 API Key，请先到「提供商」页面配置')
      return
    }

    const customProvider = blobData?.custom_providers?.find((p: any) => p.id === providerId)
    const baseUrl = customProvider?.base_url || undefined

    const configWithThinking = {
      ...roomConfig,
      thinking: thinkingMode.value,
      thinking_budget: getThinkingBudget(),
      character_cards: characterCardsMap,
    }

    const history = messages.value.map((m: any) => ({ role: m.role, speaker: m.speaker, content: m.content }))

    const resp = await fetch(`/api/rooms/${roomId}/relay`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${auth.token}`,
        'X-Api-Key': apiKey,
      },
      body: JSON.stringify({ config: configWithThinking, history, provider_id: providerId, base_url: baseUrl }),
      signal: abortController.signal,
    })

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      relayStatus.value = `错误: ${err.detail || resp.statusText}`
      return
    }

    const reader = resp.body?.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let currentEvent = ''

    function processLine(line: string) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7).trim()
      } else if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          if (currentEvent === 'token') {
            const last = messages.value[messages.value.length - 1]
            if (last?.speaker === data.speaker && last?.role === 'assistant' && last?._streaming) {
              last.content += data.delta
            } else {
              messages.value.push({ role: 'assistant', speaker: data.speaker, content: data.delta, _key: ++msgKeyCounter, _streaming: true })
            }
            scrollToBottom()
          } else if (currentEvent === 'turn_done') {
            const last = messages.value.find((m: any) => m.speaker === data.speaker && m._streaming)
            if (last) last._streaming = false
            relayStatus.value = `${data.speaker} 完成`
          } else if (currentEvent === 'round_done') {
            relayStatus.value = '保存中...'
          } else if (currentEvent === 'error') {
            relayStatus.value = `${data.speaker} 出错: ${data.error}`
          }
        } catch {}
        // Reset event type after processing data
        currentEvent = ''
      }
    }

    while (reader) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        processLine(line)
      }
    }

    // Process any remaining buffer content
    if (buffer.trim()) {
      for (const line of buffer.split('\n')) {
        processLine(line)
      }
    }

    // Save all unsaved AI messages to DB
    const unsaved = messages.value.filter((m: any) => m.role === 'assistant' && !m.id)
    for (const m of unsaved) {
      try {
        const { encrypted, iv } = await crypto.encryptData(m.content)
        const saved = await request(`/rooms/${roomId}/messages`, {
          method: 'POST',
          body: JSON.stringify({ content: encrypted, iv, speaker: m.speaker, role: 'assistant' }),
        })
        m.id = saved.id
      } catch {}
    }
    relayStatus.value = ''
  } catch (e: any) {
    if (e.name === 'AbortError') {
      relayStatus.value = '已取消'
    } else {
      relayStatus.value = `网络错误: ${e.message}`
    }
  } finally {
    relaying.value = false
    abortController = null
    scrollToBottom()
  }
}

onUnmounted(() => {
  abortController?.abort()
})
</script>
