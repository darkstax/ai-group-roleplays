<template>
  <div :class="['flex mb-3 group', isUser ? 'justify-end' : 'justify-start']">
    <!-- AI avatar (left) -->
    <div v-if="!isUser" class="flex-shrink-0 mr-2">
      <div v-if="avatarUrl" class="w-8 h-8 rounded-full overflow-hidden">
        <img :src="avatarUrl" class="w-full h-full object-cover" />
      </div>
      <div v-else class="w-8 h-8 rounded-full bg-gray-300 flex items-center justify-center text-sm font-bold text-white">
        {{ speaker?.charAt(0) || '?' }}
      </div>
    </div>

    <div :class="['max-w-2xl', isUser ? 'text-right' : '']">
      <div class="text-xs text-gray-500 mb-1 flex items-center gap-2" :class="isUser ? 'justify-end' : ''">
        <span>{{ speaker }}</span>
        <!-- Action buttons (hover) -->
        <span v-if="!isUser && showActions" class="hidden group-hover:inline-flex gap-1">
          <el-button size="small" :icon="Refresh" circle @click="$emit('refresh')" :disabled="streaming" />
          <el-button size="small" :icon="Delete" circle type="danger" @click="$emit('delete')" :disabled="streaming" />
        </span>
      </div>
      <div :class="['inline-block px-4 py-2 rounded-lg whitespace-pre-wrap text-sm', bubbleClass]">
        {{ content }}<span v-if="streaming" class="animate-pulse">▌</span>
      </div>
    </div>

    <!-- User avatar (right) -->
    <div v-if="isUser" class="flex-shrink-0 ml-2">
      <div class="w-8 h-8 rounded-full bg-blue-500 flex items-center justify-center text-sm font-bold text-white">
        U
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Refresh, Delete } from '@element-plus/icons-vue'

const props = defineProps<{
  speaker: string
  content: string
  role: string
  avatarUrl?: string
  streaming?: boolean
  showActions?: boolean
}>()

defineEmits(['refresh', 'delete'])

const isUser = computed(() => props.role === 'user')
const bubbleClass = computed(() => isUser.value ? 'bg-blue-500 text-white' : 'bg-white border')
</script>
