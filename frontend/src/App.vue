<script setup lang="ts">
import { useCryptoStore } from './stores/crypto'

const crypto = useCryptoStore()
</script>

<template>
  <div v-if="!crypto.isSecureContext" class="flex items-center justify-center min-h-screen bg-gradient-to-br from-slate-900 to-slate-700">
    <div class="max-w-lg text-center p-8">
      <div class="text-6xl mb-4">&#128274;</div>
      <h1 class="text-2xl font-bold text-white mb-4">需要安全连接</h1>
      <p class="text-slate-300 mb-4">
        本应用使用 Web Crypto API 加密您的数据，该 API 仅在安全上下文（HTTPS 或 localhost）下可用。
      </p>
      <div class="bg-slate-800 rounded-lg p-4 text-left text-sm text-slate-400">
        <p class="font-semibold text-slate-200 mb-2">解决方案：</p>
        <ul class="list-disc list-inside space-y-1">
          <li>通过 <code class="text-blue-300">localhost</code> 或 <code class="text-blue-300">127.0.0.1</code> 访问</li>
          <li>配置 HTTPS（推荐使用 Nginx 反代 + SSL 证书）</li>
          <li>Chrome 可访问 <code class="text-blue-300">chrome://flags/#unsafely-treat-insecure-origin-as-secure</code> 添加例外</li>
        </ul>
      </div>
    </div>
  </div>
  <router-view v-else />
</template>
