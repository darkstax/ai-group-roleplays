<template>
  <div :class="['chat-msg group', isUser ? 'chat-msg-user' : 'chat-msg-ai']">
    <div v-if="!isUser" class="chat-avatar" :style="avatarStyle">
      <img v-if="avatarUrl" :src="avatarUrl" class="w-full h-full object-cover rounded-full" />
      <span v-else>{{ speaker?.charAt(0) || '?' }}</span>
    </div>
    <div class="chat-body">
      <div class="chat-meta">
        <span v-if="!isUser" class="chat-name" :style="{ color: nameColor }">{{ speaker }}</span>
        <span v-else class="chat-name chat-name-user">{{ speaker }}</span>
        <span v-if="showActions" class="chat-actions hidden group-hover:inline-flex">
          <el-button size="small" :icon="Edit" circle @click="$emit('edit')" :disabled="streaming" />
          <el-button size="small" :icon="Refresh" circle @click="$emit('refresh')" :disabled="streaming" />
          <el-button size="small" :icon="Delete" circle type="danger" @click="$emit('delete')" :disabled="streaming" />
        </span>
      </div>
      <div class="chat-card" :class="isUser ? 'chat-card-user' : 'chat-card-ai'">
        {{ content }}<span v-if="streaming" class="animate-pulse">▌</span>
      </div>
    </div>
    <div v-if="isUser" class="chat-avatar chat-avatar-user">
      <span>U</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Edit, Refresh, Delete } from '@element-plus/icons-vue'

const props = defineProps<{
  speaker: string
  content: string
  role: string
  avatarUrl?: string
  streaming?: boolean
  showActions?: boolean
  borderColor?: string
  nameColor?: string
}>()

defineEmits(['edit', 'refresh', 'delete'])

const isUser = computed(() => props.role === 'user')

const avatarStyle = computed(() => {
  if (props.avatarUrl) return {}
  const color = props.borderColor || '#6366f1'
  return { background: `linear-gradient(135deg, ${color}, color-mix(in srgb, ${color}, #a855f7 40%))` }
})
</script>

<style scoped>
.chat-msg {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}
.chat-msg-user {
  justify-content: flex-end;
}
.chat-msg-ai {
  justify-content: flex-start;
}

.chat-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-size: 13px;
  font-weight: 600;
  margin-top: 18px;
}
.chat-avatar-user {
  background: var(--theme-accent-gradient);
}

.chat-body {
  max-width: 480px;
  min-width: 0;
}

.chat-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.chat-name {
  font-size: 12px;
  font-weight: 600;
}
.chat-name-user {
  color: var(--theme-accent);
}
.chat-actions {
  display: inline-flex;
  gap: 4px;
}

.chat-card {
  padding: 10px 14px;
  border-radius: 6px;
  white-space: pre-wrap;
  font-size: 13px;
  line-height: 1.6;
}
.chat-card-ai {
  background: var(--theme-card-bg);
  border: 1px solid var(--theme-border);
  border-left: 3px solid v-bind("props.borderColor || 'var(--theme-accent)'");
  color: var(--theme-text);
}
.chat-card-user {
  background: var(--theme-surface);
  border: 1px solid var(--theme-border);
  border-right: 3px solid var(--theme-accent);
  color: var(--theme-text);
  text-align: left;
}
</style>
