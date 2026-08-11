<template>
  <div class="world-books-view">
    <!-- ============ LIST VIEW ============ -->
    <template v-if="!editingBook">
      <div class="flex justify-between items-center mb-4">
        <h2 class="text-xl font-bold">世界书管理</h2>
        <div class="flex gap-2">
          <el-button @click="triggerImport">导入 JSON</el-button>
          <el-button type="primary" @click="showCreate = true">新建世界书</el-button>
        </div>
      </div>

      <!-- Desktop table -->
      <el-table v-if="!isMobile" :data="books" stripe v-loading="loading" empty-text="暂无世界书">
        <el-table-column prop="name" label="名称" min-width="160" />
        <el-table-column prop="description" label="描述" min-width="240" show-overflow-tooltip />
        <el-table-column label="条目数" width="100" align="center">
          <template #default="{ row }">
            <el-badge :value="row.entry_count ?? '-'" :max="999" type="info" />
          </template>
        </el-table-column>
        <el-table-column label="接力复用" width="110">
          <template #default="{ row }">
            <el-tag :type="row.allow_relay ? 'success' : 'info'" size="small">
              {{ row.allow_relay ? '已允许' : '未允许' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openBook(row.id)">编辑</el-button>
            <el-button size="small" @click="exportBook(row.id)">导出</el-button>
            <el-button size="small" type="danger" @click="deleteBook(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Mobile card list -->
      <div v-else class="mobile-cards" v-loading="loading">
        <div v-for="book in books" :key="book.id" class="mobile-card">
          <div class="mobile-card-body">
            <div>
              <div class="font-semibold">{{ book.name }}</div>
              <div class="text-xs" style="color:var(--theme-text-muted)">{{ book.description || '' }}</div>
              <div class="text-xs mt-1">
                <el-tag size="small" type="info">{{ book.entry_count ?? 0 }} 条目</el-tag>
                <el-tag class="ml-1" :type="book.allow_relay ? 'success' : 'info'" size="small">
                  {{ book.allow_relay ? '可用于接力' : '仅保存' }}
                </el-tag>
              </div>
            </div>
          </div>
          <div class="mobile-card-actions">
            <el-button size="small" @click="openBook(book.id)">编辑</el-button>
            <el-button size="small" @click="exportBook(book.id)">导出</el-button>
            <el-button size="small" type="danger" @click="deleteBook(book)">删除</el-button>
          </div>
        </div>
        <el-empty v-if="books.length === 0" description="暂无世界书" />
      </div>

      <!-- hidden file input for import -->
      <input
        ref="fileInput"
        type="file"
        accept=".json"
        style="display: none"
        @change="onFileSelected"
      />
    </template>

    <!-- ============ DETAIL / EDIT VIEW ============ -->
    <template v-else>
      <div class="detail-header">
        <el-button @click="backToList" :icon="ArrowLeft">返回列表</el-button>
        <span class="ml-4 text-lg font-bold">编辑世界书</span>
        <el-button class="ml-auto" type="primary" :loading="saving" @click="saveBook">
          保存
        </el-button>
      </div>

      <!-- Book meta -->
      <el-card class="mb-4" shadow="never">
        <el-form label-width="80px">
          <el-form-item label="名称">
            <el-input v-model="editingBook.name" />
          </el-form-item>
          <el-form-item label="描述">
            <el-input v-model="editingBook.description" type="textarea" :rows="2" />
          </el-form-item>
          <el-alert
            type="warning"
            show-icon
            :closable="false"
            title="明文素材库提醒"
            description="世界书条目会以明文进入全站去重素材库；聊天内容和房间配置仍按用户密钥加密。此开关只控制是否允许房间接力按关键词读取并发送给模型供应商。"
            class="mb-3"
          />
          <el-form-item label="允许用于房间接力">
            <el-switch
              v-model="editingBook.allow_relay"
              active-text="允许复用到房间接力"
              inactive-text="仅保存，不参与接力"
            />
          </el-form-item>
        </el-form>
      </el-card>

      <!-- Entry toolbar -->
      <div class="flex justify-between items-center mb-3">
        <div class="flex items-center gap-2">
          <span class="font-bold">条目列表</span>
          <el-tag type="info" size="small">{{ editingBook.entries.length }} 条</el-tag>
        </div>
        <div class="flex gap-2">
          <el-input
            v-model="entrySearch"
            placeholder="搜索条目标题或关键词..."
            clearable
            style="width: 260px"
            :prefix-icon="Search"
          />
          <el-button type="primary" @click="addEntry">添加条目</el-button>
        </div>
      </div>

      <!-- Entry list -->
      <div class="entry-list">
        <el-collapse v-model="expandedEntries" accordion>
          <el-collapse-item
            v-for="entry in filteredEntries"
            :key="entry.id"
            :name="entry.id"
          >
            <template #title>
              <div class="entry-header">
                <el-switch
                  v-model="entry.enabled"
                  size="small"
                  @click.stop
                  class="mr-2"
                />
                <span class="entry-title" :class="{ 'text-disabled': !entry.enabled }">
                  {{ entry.title || '(未命名)' }}
                </span>
                <el-tag v-if="entry.is_constant" size="small" type="warning" class="ml-2">
                  常驻
                </el-tag>
                <div class="entry-keys ml-2">
                  <el-tag
                    v-for="key in entry.keys?.slice(0, 4)"
                    :key="key"
                    size="small"
                    type="info"
                    class="mr-1"
                  >
                    {{ key }}
                  </el-tag>
                  <el-tag
                    v-if="(entry.keys?.length ?? 0) > 4"
                    size="small"
                    type="info"
                  >
                    +{{ entry.keys!.length - 4 }}
                  </el-tag>
                </div>
                <span class="inject-label ml-auto mr-2">
                  {{ injectPositionLabel(entry.inject_position) }}
                </span>
              </div>
            </template>

            <div class="entry-body">
              <el-form label-width="90px" size="small">
                <el-form-item label="标题">
                  <el-input v-model="entry.title" />
                </el-form-item>
                <el-form-item label="关键词">
                  <div class="keys-editor">
                    <el-tag
                      v-for="(key, idx) in entry.keys"
                      :key="idx"
                      closable
                      @close="entry.keys.splice(idx, 1)"
                      class="mr-1 mb-1"
                    >
                      {{ key }}
                    </el-tag>
                    <el-input
                      v-if="addingKeyFor === entry.id"
                      ref="keyInputRef"
                      v-model="newKeyValue"
                      size="small"
                      style="width: 120px"
                      @keyup.enter="confirmAddKey(entry)"
                      @blur="confirmAddKey(entry)"
                    />
                    <el-button
                      v-else
                      size="small"
                      @click="startAddKey(entry)"
                    >
                      + 关键词
                    </el-button>
                  </div>
                </el-form-item>
                <el-form-item label="内容">
                  <el-input
                    v-model="entry.content"
                    type="textarea"
                    :rows="6"
                    placeholder="注入到 AI 上下文中的内容..."
                  />
                </el-form-item>
                <el-row :gutter="16">
                  <el-col :span="8">
                    <el-form-item label="常驻注入">
                      <el-switch v-model="entry.is_constant" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="8">
                    <el-form-item label="注入位置">
                      <el-select v-model="entry.inject_position" style="width: 100%">
                        <el-option :value="0" label="0 - 系统提示前" />
                        <el-option :value="1" label="1 - 系统提示后" />
                        <el-option :value="2" label="2 - 用户消息前" />
                        <el-option :value="3" label="3 - 用户消息后" />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :span="8">
                    <el-form-item label="启用">
                      <el-switch v-model="entry.enabled" />
                    </el-form-item>
                  </el-col>
                </el-row>
              </el-form>
              <div class="entry-actions">
                <el-button size="small" @click="duplicateEntry(entry)">复制</el-button>
                <el-popconfirm title="确定删除此条目？" @confirm="deleteEntry(entry.id)">
                  <template #reference>
                    <el-button size="small" type="danger">删除</el-button>
                  </template>
                </el-popconfirm>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>

        <el-empty
          v-if="filteredEntries.length === 0"
          :description="entrySearch ? '没有匹配的条目' : '暂无条目，点击上方按钮添加'"
        />
      </div>
    </template>

    <!-- ============ CREATE DIALOG ============ -->
    <el-dialog v-model="showCreate" title="新建世界书" width="480px">
      <el-form label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="createForm.name" placeholder="世界书名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="可选描述"
          />
        </el-form-item>
        <el-alert
          type="warning"
          show-icon
          :closable="false"
          title="明文素材库提醒"
          description="世界书条目会以明文进入全站去重素材库；聊天内容和房间配置仍按用户密钥加密。此开关只控制是否允许房间接力按关键词读取并发送给模型供应商。"
          class="mb-3"
        />
        <el-form-item label="允许用于房间接力">
          <el-switch
            v-model="createForm.allow_relay"
            active-text="允许复用到房间接力"
            inactive-text="仅保存，不参与接力"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="createBook">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useResponsive } from '../composables/useResponsive'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Search } from '@element-plus/icons-vue'
import type { InputInstance } from 'element-plus'

// ─── Types ───────────────────────────────────────────────

interface WorldBookEntry {
  id: string
  title: string
  content: string
  keys: string[]
  is_constant: boolean
  enabled: boolean
  inject_position: number
}

interface WorldBookSummary {
  id: number
  name: string
  description: string
  allow_relay?: boolean | number
  entry_count?: number
  created_at: string
  updated_at: string
}

interface WorldBookDetail {
  id: number
  name: string
  description: string
  allow_relay: boolean
  entries: WorldBookEntry[]
  created_at: string
  updated_at: string
}

// ─── Composables ─────────────────────────────────────────

const { request } = useApi()
const { isMobile } = useResponsive()

// ─── List state ──────────────────────────────────────────

const books = ref<WorldBookSummary[]>([])
const loading = ref(false)

// ─── Create dialog ───────────────────────────────────────

const showCreate = ref(false)
const creating = ref(false)
const createForm = ref({ name: '', description: '', allow_relay: false })

// ─── Edit state ──────────────────────────────────────────

const editingBook = ref<WorldBookDetail | null>(null)
const saving = ref(false)
const entrySearch = ref('')
const expandedEntries = ref<string>('')

// ─── Inline key editing ──────────────────────────────────

const addingKeyFor = ref<string | null>(null)
const newKeyValue = ref('')
const keyInputRef = ref<InputInstance[]>()

// ─── File input ref ──────────────────────────────────────

const fileInput = ref<HTMLInputElement | null>(null)

// ─── Computed ────────────────────────────────────────────

const filteredEntries = computed(() => {
  if (!editingBook.value) return []
  if (!entrySearch.value.trim()) return editingBook.value.entries
  const q = entrySearch.value.toLowerCase()
  return editingBook.value.entries.filter(
    (e) =>
      e.title.toLowerCase().includes(q) ||
      e.keys.some((k) => k.toLowerCase().includes(q)) ||
      e.content.toLowerCase().includes(q)
  )
})

// ─── Lifecycle ───────────────────────────────────────────

onMounted(() => {
  fetchBooks()
})

// ─── List operations ─────────────────────────────────────

async function fetchBooks() {
  loading.value = true
  try {
    const data = await request('/worldbooks')
    books.value = data.map((book: WorldBookSummary) => ({
      ...book,
      allow_relay: Boolean(book.allow_relay),
    }))
  } catch (e: any) {
    ElMessage.error(e.message || '加载世界书列表失败')
  } finally {
    loading.value = false
  }
}

async function deleteBook(book: WorldBookSummary) {
  try {
    await ElMessageBox.confirm(
      `确定删除世界书「${book.name}」？此操作不可恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
  } catch {
    return // cancelled
  }
  try {
    await request(`/worldbooks/${book.id}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    await fetchBooks()
  } catch (e: any) {
    ElMessage.error(e.message || '删除失败')
  }
}

// ─── Create ──────────────────────────────────────────────

async function createBook() {
  if (!createForm.value.name.trim()) {
    ElMessage.warning('请输入名称')
    return
  }
  creating.value = true
  try {
    await request('/worldbooks', {
      method: 'POST',
      body: JSON.stringify({
        name: createForm.value.name.trim(),
        description: createForm.value.description.trim(),
        entries: [],
        allow_relay: createForm.value.allow_relay,
      }),
    })
    ElMessage.success('创建成功')
    showCreate.value = false
    createForm.value = { name: '', description: '', allow_relay: false }
    await fetchBooks()
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    creating.value = false
  }
}

// ─── Import ──────────────────────────────────────────────

function triggerImport() {
  fileInput.value?.click()
}

async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  let text: string
  try {
    text = await file.text()
  } catch {
    ElMessage.error('无法读取文件')
    input.value = ''
    return
  }

  let parsed: any
  try {
    parsed = JSON.parse(text)
  } catch {
    ElMessage.error('文件不是有效的 JSON')
    input.value = ''
    return
  }

  // Accept either a direct { name, entries } shape or a SillyTavern-style
  // wrapper where the first key holds the book object.
  let bookData: any = parsed
  if (!parsed.entries && typeof parsed === 'object') {
    const firstKey = Object.keys(parsed)[0]
    if (firstKey && typeof parsed[firstKey] === 'object' && parsed[firstKey].entries) {
      bookData = parsed[firstKey]
    }
  }

  if (!Array.isArray(bookData.entries)) {
    ElMessage.error('JSON 格式不正确：缺少 entries 数组')
    input.value = ''
    return
  }

  // Normalise entries to our schema
  const entries: WorldBookEntry[] = bookData.entries.map((e: any, idx: number) => ({
    id: e.id || crypto.randomUUID(),
    title: e.title || e.comment || `条目 ${idx + 1}`,
    content: e.content || '',
    keys: Array.isArray(e.keys) ? e.keys : e.key ? [e.key] : [],
    is_constant: e.is_constant ?? e.constant ?? false,
    enabled: e.enabled ?? (e.disable !== true),
    inject_position: e.inject_position ?? e.position ?? 2,
  }))

  const name = bookData.name || bookData.comment || file.name.replace(/\.json$/i, '')

  try {
    await ElMessageBox.confirm(
      '导入的世界书默认仅保存，不参与房间接力。导入后可在编辑页打开“允许用于房间接力”。',
      '导入确认',
      { type: 'warning', confirmButtonText: '继续导入', cancelButtonText: '取消' }
    )
  } catch {
    input.value = ''
    return
  }

  try {
    await request('/worldbooks', {
      method: 'POST',
      body: JSON.stringify({
        name,
        description: bookData.description || '',
        entries,
        allow_relay: false,
      }),
    })
    ElMessage.success(`已导入「${name}」（${entries.length} 条目）`)
    await fetchBooks()
  } catch (e: any) {
    ElMessage.error(e.message || '导入失败')
  }

  input.value = ''
}

// ─── Export ──────────────────────────────────────────────

async function exportBook(id: number) {
  try {
    const book: WorldBookDetail = await request(`/worldbooks/${id}`)
    const blob = new Blob([JSON.stringify(book, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${book.name || 'worldbook'}.json`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e: any) {
    ElMessage.error(e.message || '导出失败')
  }
}

// ─── Detail view ─────────────────────────────────────────

async function openBook(id: number) {
  loading.value = true
  try {
    const book: WorldBookDetail = await request(`/worldbooks/${id}`)
    // Ensure entries is an array (backend may return string if stored as JSON text)
    if (typeof book.entries === 'string') {
      book.entries = JSON.parse(book.entries)
    }
    if (!Array.isArray(book.entries)) {
      book.entries = []
    }
    editingBook.value = book
    editingBook.value.allow_relay = Boolean(book.allow_relay)
    entrySearch.value = ''
    expandedEntries.value = ''
  } catch (e: any) {
    ElMessage.error(e.message || '加载世界书失败')
  } finally {
    loading.value = false
  }
}

function backToList() {
  editingBook.value = null
  fetchBooks()
}

async function saveBook() {
  if (!editingBook.value) return
  if (!editingBook.value.name.trim()) {
    ElMessage.warning('名称不能为空')
    return
  }
  saving.value = true
  try {
    await request(`/worldbooks/${editingBook.value.id}`, {
      method: 'PUT',
      body: JSON.stringify({
        name: editingBook.value.name.trim(),
        description: editingBook.value.description?.trim() ?? '',
        entries: editingBook.value.entries,
        allow_relay: editingBook.value.allow_relay,
      }),
    })
    ElMessage.success('保存成功')
  } catch (e: any) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

// ─── Entry operations ────────────────────────────────────

function addEntry() {
  if (!editingBook.value) return
  const newEntry: WorldBookEntry = {
    id: crypto.randomUUID(),
    title: '',
    content: '',
    keys: [],
    is_constant: false,
    enabled: true,
    inject_position: 2,
  }
  editingBook.value.entries.unshift(newEntry)
  expandedEntries.value = newEntry.id
}

function duplicateEntry(entry: WorldBookEntry) {
  if (!editingBook.value) return
  const idx = editingBook.value.entries.findIndex((e) => e.id === entry.id)
  const clone: WorldBookEntry = {
    ...entry,
    id: crypto.randomUUID(),
    title: `${entry.title} (副本)`,
    keys: [...entry.keys],
  }
  editingBook.value.entries.splice(idx + 1, 0, clone)
  expandedEntries.value = clone.id
  ElMessage.success('已复制条目')
}

function deleteEntry(entryId: string) {
  if (!editingBook.value) return
  editingBook.value.entries = editingBook.value.entries.filter((e) => e.id !== entryId)
  ElMessage.success('已删除条目')
}

// ─── Inline key add ──────────────────────────────────────

function startAddKey(entry: WorldBookEntry) {
  addingKeyFor.value = entry.id
  newKeyValue.value = ''
  nextTick(() => {
    const inputs = keyInputRef.value
    if (inputs && inputs.length > 0) {
      inputs[inputs.length - 1].focus()
    }
  })
}

function confirmAddKey(entry: WorldBookEntry) {
  const val = newKeyValue.value.trim()
  if (val && !entry.keys.includes(val)) {
    entry.keys.push(val)
  }
  addingKeyFor.value = null
  newKeyValue.value = ''
}

// ─── Helpers ─────────────────────────────────────────────

function injectPositionLabel(pos: number): string {
  const map: Record<number, string> = {
    0: '系统提示前',
    1: '系统提示后',
    2: '用户消息前',
    3: '用户消息后',
  }
  return map[pos] ?? `位置${pos}`
}
</script>

<style scoped>
.world-books-view {
  padding: 4px 0;
}

.detail-header {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.entry-list {
  max-height: calc(100vh - 340px);
  overflow-y: auto;
}

.entry-header {
  display: flex;
  align-items: center;
  width: 100%;
  padding-right: 8px;
}

.entry-title {
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 200px;
}

.text-disabled {
  color: var(--el-text-color-placeholder);
}

.entry-keys {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
}

.inject-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.entry-body {
  padding: 8px 0;
}

.entry-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.keys-editor {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}

/* Override Element collapse item header to allow our custom layout */
:deep(.el-collapse-item__header) {
  height: auto;
  min-height: 48px;
  padding: 4px 0;
}

.mobile-cards { display:flex; flex-direction:column; gap:8px; }
.mobile-card { background:var(--theme-card-bg); border:1px solid var(--theme-border); border-radius:8px; padding:12px; }
.mobile-card-body { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.mobile-card-actions { display:flex; gap:8px; }
</style>
