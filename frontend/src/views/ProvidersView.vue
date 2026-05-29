<template>
  <div>
    <div class="mb-4">
      <h2 class="text-xl font-bold">AI 服务商配置</h2>
      <p class="text-sm mt-1" style="color: var(--theme-text-muted)">
        管理各个 AI 服务商的 API Key，密钥会加密存储在服务端。
      </p>
    </div>

    <el-card v-loading="loading">
      <el-table :data="providers" stripe>
        <el-table-column prop="name" label="服务商" width="140" />
        <el-table-column prop="base_url" label="Base URL" min-width="200">
          <template #default="{ row }">
            <span class="text-xs font-mono" style="color: var(--theme-text-muted)">{{ row.base_url }}</span>
          </template>
        </el-table-column>
        <el-table-column label="支持模型" min-width="240">
          <template #default="{ row }">
            <el-tag
              v-for="model in row.models"
              :key="model"
              size="small"
              class="mr-1 mb-1"
            >
              {{ model }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="API Key" min-width="320">
          <template #default="{ row }">
            <el-input
              v-model="apiKeyInputs[row.id]"
              type="password"
              show-password
              placeholder="sk-..."
              size="small"
              @change="saveApiKey(row.id)"
            >
              <template #append>
                <el-button
                  :loading="savingId === row.id"
                  @click="saveApiKey(row.id)"
                >
                  保存
                </el-button>
              </template>
            </el-input>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!loading && providers.length === 0" description="暂无可用服务商" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import { useCryptoStore } from '../stores/crypto'
import { ElMessage } from 'element-plus'

interface Provider {
  id: string
  name: string
  base_url: string
  models: string[]
}

const { request } = useApi()
const crypto = useCryptoStore()

const providers = ref<Provider[]>([])
const apiKeyInputs = reactive<Record<string, string>>({})
const loading = ref(true)
const savingId = ref<string | null>(null)

onMounted(async () => {
  try {
    // Fetch provider list and decrypt the user's blob in parallel
    const [providersRes, blobData] = await Promise.all([
      request('/providers'),
      crypto.tryRestore(),
    ])

    providers.value = providersRes.providers ?? []

    // Pre-fill existing API keys from the encrypted blob
    if (blobData?.api_keys) {
      for (const [id, key] of Object.entries(blobData.api_keys as Record<string, string>)) {
        apiKeyInputs[id] = key
      }
    }
  } catch (e: any) {
    ElMessage.error('加载失败：' + e.message)
  } finally {
    loading.value = false
  }
})

async function saveApiKey(providerId: string) {
  savingId.value = providerId
  try {
    // Read current blob, merge in the updated key, re-encrypt, and save
    const blobData = await crypto.tryRestore()
    if (!blobData) {
      ElMessage.error('无法读取加密数据，请重新登录')
      return
    }

    const updatedBlob = {
      ...blobData,
      api_keys: {
        ...(blobData.api_keys ?? {}),
        [providerId]: apiKeyInputs[providerId] || '',
      },
    }

    const { encrypted, iv } = await crypto.encryptData(updatedBlob)
    const salt = localStorage.getItem('salt')
    if (!salt) {
      ElMessage.error('salt 数据丢失，请重新登录')
      return
    }

    await request('/users/me/blob', {
      method: 'PUT',
      body: JSON.stringify({ encrypted_blob: encrypted, salt, iv }),
    })

    ElMessage.success(`${providerId} API Key 已保存`)
  } catch (e: any) {
    ElMessage.error('保存失败：' + e.message)
  } finally {
    savingId.value = null
  }
}
</script>
