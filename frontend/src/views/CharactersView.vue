<template>
  <div>
    <div class="mb-4 flex justify-between items-center">
      <h2 class="text-xl font-bold">角色卡管理</h2>
      <el-button type="primary" @click="openCreate">新建角色</el-button>
    </div>

    <!-- Desktop table -->
    <el-table v-if="!isMobile" :data="characters" stripe v-loading="loading">
      <el-table-column label="头像" width="70">
        <template #default="{ row }">
          <div class="avatar-cell">
            <img
              v-if="row.avatar_url"
              :src="row.avatar_url"
              class="avatar-thumb"
              @error="($event.target as HTMLImageElement).style.display='none'"
            />
            <span v-else class="avatar-initial">{{ (row.name || '?')[0] }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="角色名" />
      <el-table-column prop="model" label="模型" width="160">
        <template #default="{ row }">
          <span v-if="row.model">{{ row.model }}</span>
          <span v-else style="color: var(--theme-text-muted)">跟随房间默认</span>
        </template>
      </el-table-column>
      <el-table-column label="接力复用" width="110">
        <template #default="{ row }">
          <el-tag :type="row.allow_relay ? 'success' : 'info'" size="small">
            {{ row.allow_relay ? '已允许' : '未允许' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="200" />
      <el-table-column prop="updated_at" label="更新时间" width="200" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="deleteCharacter(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Mobile card list -->
    <div v-else class="mobile-cards" v-loading="loading">
      <div v-for="char in characters" :key="char.id" class="mobile-card">
        <div class="mobile-card-body">
          <div class="flex items-center gap-3">
            <div class="avatar-cell">
              <img
                v-if="char.avatar_url"
                :src="char.avatar_url"
                class="avatar-thumb"
                @error="($event.target as HTMLImageElement).style.display='none'"
              />
              <span v-else class="avatar-initial">{{ (char.name || '?')[0] }}</span>
            </div>
            <div>
              <div class="font-semibold">{{ char.name }}</div>
              <div class="text-xs" style="color:var(--theme-text-muted)">{{ char.model || '跟随房间默认' }}</div>
              <el-tag class="mt-1" :type="char.allow_relay ? 'success' : 'info'" size="small">
                {{ char.allow_relay ? '可用于接力' : '仅保存，不参与接力' }}
              </el-tag>
            </div>
          </div>
        </div>
        <div class="mobile-card-actions">
          <el-button size="small" @click="openEdit(char)">编辑</el-button>
          <el-button size="small" type="danger" @click="deleteCharacter(char)">删除</el-button>
        </div>
      </div>
      <el-empty v-if="characters.length === 0" description="暂无角色卡" />
    </div>

    <!-- Create Dialog -->
    <el-dialog v-model="showCreate" title="新建角色" width="700px" destroy-on-close>
      <el-form label-position="top">
        <el-form-item label="角色名">
          <el-input v-model="form.name" placeholder="输入角色名称" />
        </el-form-item>
        <el-form-item label="头像 URL">
          <div class="flex items-center gap-3 w-full">
            <el-input v-model="form.avatar_url" placeholder="输入头像图片地址（可选）" clearable />
            <div class="avatar-preview" v-if="form.avatar_url">
              <img :src="form.avatar_url" @error="($event.target as HTMLImageElement).style.display='none'" />
            </div>
            <div class="avatar-preview avatar-initial-preview" v-else>
              {{ (form.name || '?')[0] }}
            </div>
          </div>
        </el-form-item>
        <el-form-item label="模型">
          <el-select v-model="form.model" placeholder="跟随房间默认" clearable filterable allow-create style="width:100%">
            <el-option v-for="m in allModels" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="温度 (Temperature)">
          <div class="flex items-center gap-4 w-full">
            <el-slider
              v-model="form.temperature"
              :min="0"
              :max="2"
              :step="0.1"
              class="flex-1"
            />
            <span class="w-10 text-center font-mono">{{ form.temperature.toFixed(1) }}</span>
          </div>
        </el-form-item>
        <el-form-item>
          <template #label>
            <div class="flex items-center justify-between w-full">
              <span>角色卡内容</span>
              <el-button size="small" @click="triggerImport('create')">
                <el-icon class="mr-1"><Upload /></el-icon>
                从文件导入
              </el-button>
            </div>
          </template>
          <el-input
            v-model="form.card_text"
            type="textarea"
            :autosize="{ minRows: 10, maxRows: 30 }"
            placeholder="粘贴或输入角色卡 Markdown 内容..."
          />
        </el-form-item>
        <el-alert
          type="warning"
          show-icon
          :closable="false"
          title="明文素材库提醒"
          description="角色卡内容会以明文进入全站去重素材库；聊天内容和房间配置仍按用户密钥加密。此开关只控制是否允许房间接力读取并发送给模型供应商。"
          class="mb-3"
        />
        <el-form-item label="允许用于房间接力">
          <el-switch
            v-model="form.allow_relay"
            active-text="允许复用到房间接力"
            inactive-text="仅保存，不参与接力"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="createCharacter" :loading="saving">创建</el-button>
      </template>
    </el-dialog>

    <!-- Edit Dialog -->
    <el-dialog v-model="showEdit" title="编辑角色" width="700px" destroy-on-close>
      <el-form label-position="top">
        <el-form-item label="角色名">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="头像 URL">
          <div class="flex items-center gap-3 w-full">
            <el-input v-model="editForm.avatar_url" placeholder="输入头像图片地址（可选）" clearable />
            <div class="avatar-preview" v-if="editForm.avatar_url">
              <img :src="editForm.avatar_url" @error="($event.target as HTMLImageElement).style.display='none'" />
            </div>
            <div class="avatar-preview avatar-initial-preview" v-else>
              {{ (editForm.name || '?')[0] }}
            </div>
          </div>
        </el-form-item>
        <el-form-item label="模型">
          <el-select v-model="editForm.model" placeholder="跟随房间默认" clearable filterable allow-create style="width:100%">
            <el-option v-for="m in allModels" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="温度 (Temperature)">
          <div class="flex items-center gap-4 w-full">
            <el-slider
              v-model="editForm.temperature"
              :min="0"
              :max="2"
              :step="0.1"
              class="flex-1"
            />
            <span class="w-10 text-center font-mono">{{ editForm.temperature.toFixed(1) }}</span>
          </div>
        </el-form-item>
        <el-form-item>
          <template #label>
            <div class="flex items-center justify-between w-full">
              <span>角色卡内容</span>
              <el-button size="small" @click="triggerImport('edit')">
                <el-icon class="mr-1"><Upload /></el-icon>
                从文件导入
              </el-button>
            </div>
          </template>
          <el-input
            v-model="editForm.card_text"
            type="textarea"
            :autosize="{ minRows: 10, maxRows: 30 }"
            placeholder="角色卡 Markdown 内容..."
          />
        </el-form-item>
        <el-alert
          type="warning"
          show-icon
          :closable="false"
          title="明文素材库提醒"
          description="角色卡内容会以明文进入全站去重素材库；聊天内容和房间配置仍按用户密钥加密。此开关只控制是否允许房间接力读取并发送给模型供应商。"
          class="mb-3"
        />
        <el-form-item label="允许用于房间接力">
          <el-switch
            v-model="editForm.allow_relay"
            active-text="允许复用到房间接力"
            inactive-text="仅保存，不参与接力"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEdit = false">取消</el-button>
        <el-button type="primary" @click="updateCharacter" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- Hidden file input for import -->
    <input
      ref="fileInput"
      type="file"
      accept=".txt,.md"
      style="display: none"
      @change="onFileSelected"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useResponsive } from '../composables/useResponsive'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Upload } from '@element-plus/icons-vue'

interface Character {
  id: number
  name: string
  card_text?: string
  model?: string
  temperature?: number
  avatar_url?: string
  allow_relay?: boolean | number
  created_at: string
  updated_at: string
}

const { request } = useApi()
const { isMobile } = useResponsive()

const characters = ref<Character[]>([])
const loading = ref(false)
const saving = ref(false)
const allModels = ref<string[]>([])

// Create dialog state
const showCreate = ref(false)
const form = ref({ name: '', card_text: '', model: '', temperature: 0.7, avatar_url: '', allow_relay: false })

// Edit dialog state
const showEdit = ref(false)
const editForm = ref({ id: 0, name: '', card_text: '', model: '', temperature: 0.7, avatar_url: '', allow_relay: false })

// File import
const fileInput = ref<HTMLInputElement>()
let importTarget: 'create' | 'edit' = 'create'

async function fetchCharacters() {
  loading.value = true
  try {
    const [chars, provRes] = await Promise.all([
      request('/characters'),
      request('/providers').catch(() => ({providers:[]}))
    ])
    characters.value = chars
    // Build models list from all providers' cached models + all characters
    const modelSet = new Set<string>()
    for (const p of (provRes.providers ?? [])) {
      for (const m of (p.models ?? [])) modelSet.add(m)
    }
    for (const c of characters.value) {
      if (c.model) modelSet.add(c.model)
    }
    allModels.value = [...modelSet].sort()
  } catch (e: any) {
    ElMessage.error(`加载失败: ${e.message}`)
  } finally {
    loading.value = false
  }
}

onMounted(fetchCharacters)

function openCreate() {
  form.value = { name: '', card_text: '', model: '', temperature: 0.7, avatar_url: '', allow_relay: false }
  showCreate.value = true
}

async function openEdit(row: Character) {
  try {
    const detail = await request(`/characters/${row.id}`)
    editForm.value = {
      id: detail.id,
      name: detail.name,
      card_text: detail.card_text || '',
      model: detail.model || '',
      temperature: detail.temperature ?? 0.7,
      avatar_url: detail.avatar_url || '',
      allow_relay: Boolean(detail.allow_relay),
    }
    showEdit.value = true
  } catch (e: any) {
    ElMessage.error(`加载角色失败: ${e.message}`)
  }
}

async function createCharacter() {
  if (!form.value.name.trim()) {
    ElMessage.warning('请输入角色名')
    return
  }
  saving.value = true
  try {
    await request('/characters', {
      method: 'POST',
      body: JSON.stringify({
        name: form.value.name,
        card_text: form.value.card_text,
        model: form.value.model || undefined,
        temperature: form.value.temperature,
        avatar_url: form.value.avatar_url || undefined,
        allow_relay: form.value.allow_relay,
      }),
    })
    ElMessage.success('角色创建成功')
    showCreate.value = false
    await fetchCharacters()
  } catch (e: any) {
    ElMessage.error(`创建失败: ${e.message}`)
  } finally {
    saving.value = false
  }
}

async function updateCharacter() {
  if (!editForm.value.name.trim()) {
    ElMessage.warning('请输入角色名')
    return
  }
  saving.value = true
  try {
    await request(`/characters/${editForm.value.id}`, {
      method: 'PUT',
      body: JSON.stringify({
        name: editForm.value.name,
        card_text: editForm.value.card_text,
        model: editForm.value.model || undefined,
        temperature: editForm.value.temperature,
        avatar_url: editForm.value.avatar_url || undefined,
        allow_relay: editForm.value.allow_relay,
      }),
    })
    ElMessage.success('保存成功')
    showEdit.value = false
    await fetchCharacters()
  } catch (e: any) {
    ElMessage.error(`保存失败: ${e.message}`)
  } finally {
    saving.value = false
  }
}

async function deleteCharacter(row: Character) {
  try {
    await ElMessageBox.confirm(`确定删除角色「${row.name}」？此操作不可撤销。`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await request(`/characters/${row.id}`, { method: 'DELETE' })
    ElMessage.success('角色已删除')
    await fetchCharacters()
  } catch (e: any) {
    if (e !== 'cancel' && e?.action !== 'cancel') {
      ElMessage.error(`删除失败: ${e.message}`)
    }
  }
}

function triggerImport(target: 'create' | 'edit') {
  importTarget = target
  // Reset the file input so re-selecting the same file triggers change
  if (fileInput.value) fileInput.value.value = ''
  fileInput.value?.click()
}

function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  const reader = new FileReader()
  reader.onload = () => {
    const text = reader.result as string
    if (importTarget === 'create') {
      form.value.card_text = text
      // Auto-fill name from filename if empty
      if (!form.value.name.trim()) {
        form.value.name = file.name.replace(/\.(txt|md)$/i, '')
      }
    } else {
      editForm.value.card_text = text
    }
    ElMessage.success(`已导入 ${file.name}（${(file.size / 1024).toFixed(1)} KB）`)
  }
  reader.onerror = () => {
    ElMessage.error('文件读取失败')
  }
  reader.readAsText(file)
}
</script>

<style scoped>
.avatar-cell {
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-thumb {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  object-fit: cover;
}

.avatar-initial {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #409eff;
  color: #fff;
  font-size: 16px;
  font-weight: 600;
}

.avatar-preview {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  border: 2px solid #dcdfe6;
}

.avatar-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-initial-preview {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #409eff;
  color: #fff;
  font-size: 18px;
  font-weight: 600;
}

.mobile-cards { display:flex; flex-direction:column; gap:8px; }
.mobile-card { background:var(--theme-card-bg); border:1px solid var(--theme-border); border-radius:8px; padding:12px; }
.mobile-card-body { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.mobile-card-actions { display:flex; gap:8px; }
</style>
