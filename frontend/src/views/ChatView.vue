<template>
  <div class="flex flex-col h-[calc(100vh-120px)]">
    <div class="flex items-center justify-between mb-4">
      <h2 class="text-xl font-bold">{{ roomName }}</h2>
      <div class="flex gap-2">
        <el-button size="small" @click="$router.push(`/rooms/${roomId}/settings`)">⚙ 设置</el-button>
        <el-tag :type="autoRelay ? 'success' : 'info'">{{ autoRelay ? '自动接力' : '手动模式' }}</el-tag>
      </div>
    </div>

    <div ref="chatArea" class="flex-1 overflow-y-auto p-4 bg-gray-100 rounded-lg mb-4">
      <ChatBubble v-for="msg in messages" :key="msg.id || msg._key" :speaker="msg.speaker" :content="msg.content" :role="msg.role" />
      <div v-if="relayStatus" class="text-sm text-gray-500 text-center mt-2 py-2">{{ relayStatus }}</div>
    </div>

    <div class="flex gap-2">
      <el-input v-model="inputText" placeholder="输入消息..." @keyup.enter="sendMessage" :disabled="relaying" class="flex-1" />
      <el-button type="primary" @click="sendMessage" :loading="relaying">发送</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useAuthStore } from '../stores/auth'
import ChatBubble from '../components/ChatBubble.vue'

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
let roomConfig: any = null
let msgKeyCounter = 0

function scrollToBottom() {
  nextTick(() => {
    if (chatArea.value) chatArea.value.scrollTop = chatArea.value.scrollHeight
  })
}

onMounted(async () => {
  const room = await request(`/rooms/${roomId}`)
  roomName.value = room.name
  roomConfig = JSON.parse(await crypto.decrypt(room.encrypted_config, room.config_iv, crypto.derivedKey!))
  autoRelay.value = roomConfig.auto_relay ?? true

  const msgs = await request(`/rooms/${roomId}/messages`)
  messages.value = await Promise.all(msgs.map(async (m: any) => ({
    ...m,
    _key: ++msgKeyCounter,
    content: m.iv ? await crypto.decrypt(m.content, m.iv, crypto.derivedKey!) : m.content,
  })))
  scrollToBottom()
})

async function sendMessage() {
  if (!inputText.value.trim() || relaying.value) return
  const userText = inputText.value

  // Encrypt and save user message
  const { encrypted, iv } = await crypto.encryptData(userText)
  const saved = await request(`/rooms/${roomId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content: encrypted, iv, speaker: '用户' }),
  })
  messages.value.push({ id: saved.id, role: 'user', speaker: '用户', content: userText, _key: ++msgKeyCounter })
  inputText.value = ''
  scrollToBottom()

  if (!autoRelay.value) return

  // Trigger relay
  relaying.value = true
  relayStatus.value = '接力中...'

  // Resolve API key and provider from config
  const firstChar = roomConfig.characters?.[0]
  const providerId = firstChar?.provider_id || 'deepseek'
  const blobData = await crypto.tryRestore()
  const apiKey = blobData?.api_keys?.[providerId] || ''
  const customProvider = blobData?.custom_providers?.find((p: any) => p.id === providerId)
  const baseUrl = customProvider?.base_url || undefined

  const history = messages.value.map((m: any) => ({ role: m.role, speaker: m.speaker, content: m.content }))

  try {
    const resp = await fetch(`/api/rooms/${roomId}/relay`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${auth.token}`,
        'X-Api-Key': apiKey,
      },
      body: JSON.stringify({ config: roomConfig, history, provider_id: providerId, base_url: baseUrl }),
    })

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      relayStatus.value = `错误: ${err.detail || resp.statusText}`
      relaying.value = false
      return
    }

    const reader = resp.body?.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let currentEvent = ''

    while (reader) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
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
              relayStatus.value = ''
            } else if (currentEvent === 'error') {
              relayStatus.value = `${data.speaker} 出错: ${data.error}`
            }
          } catch {}
        }
      }
    }
  } catch (e: any) {
    relayStatus.value = `网络错误: ${e.message}`
  }

  relaying.value = false
  scrollToBottom()
}
</script>
