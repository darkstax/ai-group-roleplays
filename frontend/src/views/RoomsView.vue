<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">房间管理</h2>
      <el-button type="primary" @click="showCreate = true">新建房间</el-button>
    </div>

    <!-- Desktop table -->
    <el-table v-if="!isMobile" :data="rooms" stripe>
      <el-table-column prop="name" label="房间名" />
      <el-table-column prop="created_at" label="创建时间" width="200" />
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/rooms/${row.id}`)">进入</el-button>
          <el-button size="small" @click="$router.push(`/rooms/${row.id}/settings`)">设置</el-button>
          <el-button size="small" type="danger" @click="deleteRoom(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Mobile card list -->
    <div v-else class="mobile-cards">
      <div v-for="room in rooms" :key="room.id" class="mobile-card">
        <div class="mobile-card-body" style="flex-wrap:wrap; gap:4px;">
          <div>
            <div class="font-semibold">{{ room.name }}</div>
            <div class="text-xs" style="color:var(--theme-text-muted)">{{ room.created_at }}</div>
          </div>
        </div>
        <div class="mobile-card-actions">
          <el-button size="small" @click="$router.push(`/rooms/${room.id}`)">进入</el-button>
          <el-button size="small" @click="$router.push(`/rooms/${room.id}/settings`)">设置</el-button>
          <el-button size="small" type="danger" @click="deleteRoom(room.id)">删除</el-button>
        </div>
      </div>
      <el-empty v-if="rooms.length === 0" description="暂无房间" />
    </div>

    <el-dialog v-model="showCreate" title="新建房间">
      <el-form>
        <el-form-item label="房间名">
          <el-input v-model="newRoomName" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="createRoom">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useResponsive } from '../composables/useResponsive'
import { useCryptoStore } from '../stores/crypto'
import { ElMessage } from 'element-plus'

const { request } = useApi()
const { isMobile } = useResponsive()
const crypto = useCryptoStore()
const rooms = ref<any[]>([])
const showCreate = ref(false)
const newRoomName = ref('')

onMounted(async () => {
  rooms.value = await request('/rooms')
})

async function createRoom() {
  if (!crypto.derivedKey) {
    await crypto.tryRestore()
  }
  if (!crypto.derivedKey) {
    ElMessage.error('加密密钥未就绪，请重新登录')
    return
  }
  const defaultConfig = {
    system_prompt: '你是一个角色扮演AI，用第一人称说话，禁止OOC。',
    characters: [],
    relay_order: [],
    history_depth: 4,
    auto_relay: true,
  }
  const { encrypted, iv } = await crypto.encryptData(defaultConfig)
  await request('/rooms', {
    method: 'POST',
    body: JSON.stringify({ name: newRoomName.value, encrypted_config: encrypted, config_iv: iv }),
  })
  rooms.value = await request('/rooms')
  showCreate.value = false
  newRoomName.value = ''
  ElMessage.success('房间创建成功')
}

async function deleteRoom(id: number) {
  await request(`/rooms/${id}`, { method: 'DELETE' })
  rooms.value = await request('/rooms')
  ElMessage.success('房间已删除')
}
</script>

<style scoped>
.mobile-cards { display:flex; flex-direction:column; gap:8px; }
.mobile-card { background:var(--theme-card-bg); border:1px solid var(--theme-border); border-radius:8px; padding:12px; }
.mobile-card-body { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.mobile-card-actions { display:flex; gap:8px; }
</style>
