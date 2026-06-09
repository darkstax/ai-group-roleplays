<template>
  <div class="dashboard">
    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-row">
      <el-col :xs="12" :sm="12" :md="6" v-for="card in statsCards" :key="card.title">
        <el-card :shadow="isMobile ? 'never' : 'hover'" class="stat-card" :body-style="{ padding: '20px' }">
          <div class="stat-inner">
            <div class="stat-icon" :style="{ background: card.color }">
              <el-icon :size="20"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ card.value }}</div>
              <div class="stat-label">{{ card.title }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 管理员专属统计 -->
    <el-row :gutter="20" class="mt-5" v-if="isAdmin">
      <el-col :xs="12" :sm="12" :md="6" v-for="card in adminStatsCards" :key="card.title">
        <el-card :shadow="isMobile ? 'never' : 'hover'" class="stat-card" :body-style="{ padding: '20px' }">
          <div class="stat-inner">
            <div class="stat-icon" :style="{ background: card.color }">
              <el-icon :size="20"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ card.value }}</div>
              <div class="stat-label">{{ card.title }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 最近房间 + 快速操作 -->
    <el-row :gutter="20" class="mt-5">
      <el-col :span="isMobile ? 24 : 16">
        <el-card>
          <template #header>
            <div class="flex items-center justify-between">
              <span class="font-semibold">最近房间</span>
              <el-button size="small" type="primary" @click="$router.push('/rooms')">全部房间</el-button>
            </div>
          </template>
          <div v-if="recentRooms.length === 0" class="py-8 text-center" style="color: var(--theme-text-muted)">
            <el-icon :size="40" class="mb-2"><Folder /></el-icon>
            <p>还没有房间，创建一个开始吧</p>
          </div>
          <div v-else class="room-list">
            <div
              v-for="room in recentRooms"
              :key="room.id"
              class="room-item flex items-center justify-between py-3 px-2 cursor-pointer"
              style="border-bottom: 1px solid var(--theme-border)"
              @click="$router.push(`/rooms/${room.id}`)"
            >
              <div class="flex items-center gap-3">
                <el-icon :size="18"><ChatDotRound /></el-icon>
                <span class="font-medium">{{ room.name }}</span>
                <el-tag v-if="room.charCount" size="small" type="info">{{ room.charCount }} 角色</el-tag>
              </div>
              <div class="text-xs" style="color: var(--theme-text-muted)">
                {{ formatTime(room.updated_at) }}
              </div>
            </div>
          </div>
        </el-card>

        <!-- 管理员：最近活动 -->
        <el-card class="mt-4" v-if="isAdmin">
          <template #header><span class="font-semibold">邀请码使用情况</span></template>
          <div v-if="recentInvites.length === 0" class="text-center py-4" style="color: var(--theme-text-muted)">
            暂无邀请码数据
          </div>
          <div v-else class="room-list">
            <div
              v-for="inv in recentInvites"
              :key="inv.id"
              class="room-item flex items-center justify-between py-3 px-2"
              style="border-bottom: 1px solid var(--theme-border)"
            >
              <div class="flex items-center gap-3">
                <el-icon :size="16"><Tickets /></el-icon>
                <span class="font-mono text-sm">{{ inv.code?.slice(0, 12) }}...</span>
              </div>
              <div class="flex items-center gap-3">
                <el-tag :type="inv.is_used ? 'success' : 'info'" size="small">
                  {{ inv.is_used ? '已使用' : '未使用' }}
                </el-tag>
                <span v-if="inv.used_by_name" class="text-xs" style="color: var(--theme-text-muted)">
                  {{ inv.used_by_name }}
                </span>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="isMobile ? 24 : 8" class="mt-4 md:mt-0">
        <el-card>
          <template #header><span class="font-semibold">快速操作</span></template>
          <div class="quick-actions">
            <el-button class="quick-btn" @click="$router.push('/rooms')">
              <el-icon size="18" class="mr-2"><Plus /></el-icon>创建新房间
            </el-button>
            <el-button class="quick-btn" @click="$router.push('/library/characters')">
              <el-icon size="18" class="mr-2"><User /></el-icon>管理角色卡
            </el-button>
            <el-button class="quick-btn" @click="$router.push('/library/worldbooks')">
              <el-icon size="18" class="mr-2"><Collection /></el-icon>管理世界书
            </el-button>
            <el-button class="quick-btn" @click="$router.push('/providers')">
              <el-icon size="18" class="mr-2"><Connection /></el-icon>配置服务商
            </el-button>
          </div>
        </el-card>

        <!-- 管理员快捷入口 -->
        <el-card class="mt-4" v-if="isAdmin">
          <template #header><span class="font-semibold">管理后台</span></template>
          <div class="quick-actions">
            <el-button class="quick-btn" @click="$router.push('/admin/invites')">
              <el-icon size="18" class="mr-2"><Tickets /></el-icon>邀请码管理
            </el-button>
            <el-button class="quick-btn" @click="$router.push('/admin/users')">
              <el-icon size="18" class="mr-2"><User /></el-icon>用户管理
            </el-button>
          </div>
        </el-card>

        <!-- 角色统计 -->
        <el-card class="mt-4" v-if="characterStats.mostUsed">
          <template #header><span class="font-semibold">角色统计</span></template>
          <div class="space-y-2 text-sm" style="color: var(--theme-text-secondary)">
            <div class="flex justify-between">
              <span>最常用角色</span>
              <span class="font-medium">{{ characterStats.mostUsed }}</span>
            </div>
            <div class="flex justify-between">
              <span>最常用模型</span>
              <span class="font-medium">{{ characterStats.mostUsedModel || '--' }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { useAuthStore } from '../stores/auth'
import { useResponsive } from '../composables/useResponsive'
import { ChatDotRound, Folder, Plus, User, Collection, Connection, Grid, Notebook, Tickets } from '@element-plus/icons-vue'

const { request } = useApi()
const crypto = useCryptoStore()
const auth = useAuthStore()
const { isMobile } = useResponsive()

const isAdmin = computed(() => auth.isAdmin)

// 统计数字
const roomCount = ref(0)
const characterCount = ref(0)
const worldBookCount = ref(0)
const providerCount = ref(0)

// 管理员统计
const userCount = ref(0)
const activeInviteCount = ref(0)
const totalInviteCount = ref(0)
const recentInvites = ref<any[]>([])

const recentRooms = ref<any[]>([])
const characterStats = reactive({
  mostUsed: '',
  mostUsedModel: 'deepseek-chat',
})

const statsCards = computed(() => [
  { title: '房间',     value: roomCount.value,        icon: Grid,       color: 'var(--theme-accent)' },
  { title: '角色卡',   value: characterCount.value,    icon: User,       color: '#67c23a' },
  { title: '世界书',   value: worldBookCount.value,    icon: Notebook,   color: '#e6a23c' },
  { title: '服务商',   value: providerCount.value,     icon: Connection, color: '#909399' },
])

const adminStatsCards = computed(() => [
  { title: '用户总数',   value: userCount.value,       icon: User,       color: '#409eff' },
  { title: '可用邀请码', value: activeInviteCount.value, icon: Tickets,   color: '#67c23a' },
  { title: '已生成邀请码', value: totalInviteCount.value, icon: Notebook, color: '#e6a23c' },
])

function formatTime(ts: string | null) {
  if (!ts) return '--'
  const d = new Date(ts)
  const now = new Date()
  const diff = now.getTime() - d.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  return d.toLocaleDateString('zh-CN')
}

onMounted(async () => {
  try {
    const [rooms, chars, worldbooks, provRes] = await Promise.all([
      request('/rooms'),
      request('/characters'),
      request('/worldbooks'),
      request('/providers'),
    ])

    roomCount.value = rooms.length
    characterCount.value = chars.length
    worldBookCount.value = worldbooks.length
    providerCount.value = (provRes.providers || []).length

    // 最近房间
    recentRooms.value = rooms
      .sort((a: any, b: any) => {
        const da = new Date(a.updated_at || a.created_at || 0).getTime()
        const db = new Date(b.updated_at || b.created_at || 0).getTime()
        return db - da
      })
      .slice(0, 5)

    // 角色统计
    if (rooms.length > 0) {
      const charCounts: Record<string, number> = {}
      const modelCounts: Record<string, number> = {}
      for (const room of rooms) {
        try {
          if (room.config_iv && crypto.derivedKey) {
            const config = JSON.parse(await crypto.decrypt(room.encrypted_config, room.config_iv, crypto.derivedKey))
            const charIds = config.character_ids || (config.character_id ? [config.character_id] : [])
            for (const cid of charIds) {
              const char = chars.find((c: any) => String(c.id) === String(cid))
              if (char) charCounts[char.name] = (charCounts[char.name] || 0) + 1
            }
            if (config.model) modelCounts[config.model] = (modelCounts[config.model] || 0) + 1
          }
        } catch {}
      }
      let maxChar = '', maxCC = 0
      for (const [name, c] of Object.entries(charCounts)) {
        if (c > maxCC) { maxCC = c; maxChar = name }
      }
      characterStats.mostUsed = maxChar || '--'
      let maxModel = '', maxMC = 0
      for (const [m, c] of Object.entries(modelCounts)) {
        if (c > maxMC) { maxMC = c; maxModel = m }
      }
      characterStats.mostUsedModel = maxModel || '--'
    }

    // 管理员数据
    if (isAdmin.value) {
      try {
        const [invites, users] = await Promise.all([
          request('/admin/invites'),
          request('/admin/users'),
        ])
        userCount.value = users.length
        totalInviteCount.value = invites.length
        activeInviteCount.value = invites.filter((i: any) => !i.is_used).length
        recentInvites.value = invites.slice(0, 5)
      } catch {
        // 可能提权过期，静默失败
      }
    }
  } catch {}
})
</script>

<style scoped>
.dashboard {
  max-width: 1100px;
  margin: 0 auto;
}
.stat-card {
  border-radius: 10px;
  margin-bottom: 0;
}
.stat-inner {
  display: flex;
  align-items: center;
  gap: 16px;
}
.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}
.stat-info {
  min-width: 0;
}
.stat-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}
.stat-label {
  font-size: 12px;
  color: var(--theme-text-muted);
  margin-top: 2px;
}
.room-list {
  max-height: 300px;
  overflow-y: auto;
}
.room-item {
  transition: background 0.15s;
}
.room-item:hover {
  background: var(--theme-surface-hover);
}
.quick-actions {
  padding: 4px 0;
  display: flex;
  flex-direction: column;
}
.quick-btn {
  width: 100%;
  margin-left: 0 !important;   /* 覆盖 EP 相邻按钮的 margin-left:12px */
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  justify-content: flex-start;
}
.quick-btn:last-child {
  margin-bottom: 0;
}
@media (max-width: 768px) {
  .stat-value { font-size: 22px; }
  .stat-icon { width: 40px; height: 40px; border-radius: 10px; }
  .dashboard { padding: 0 8px; }
}
</style>
