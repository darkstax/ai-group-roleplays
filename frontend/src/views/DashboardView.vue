<template>
  <div>
    <el-row :gutter="20">
      <el-col :span="8">
        <el-card>
          <template #header>房间数</template>
          <div class="text-3xl font-bold">{{ roomCount }}</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'

const { request } = useApi()
const roomCount = ref(0)

onMounted(async () => {
  try {
    const rooms = await request('/rooms')
    roomCount.value = rooms.length
  } catch {}
})
</script>
