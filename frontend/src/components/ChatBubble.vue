<template>
  <div :class="['flex mb-3', isUser ? 'justify-end' : 'justify-start']">
    <div :class="['max-w-2xl', isUser ? 'text-right' : '']">
      <div class="text-xs text-gray-500 mb-1">{{ speaker }}</div>
      <div :class="['inline-block px-4 py-2 rounded-lg whitespace-pre-wrap', bubbleClass]">
        {{ content }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ speaker: string; content: string; role: string }>()
const isUser = computed(() => props.role === 'user')
const bubbleClass = computed(() => isUser.value ? 'bg-blue-500 text-white' : 'bg-white border')
</script>
