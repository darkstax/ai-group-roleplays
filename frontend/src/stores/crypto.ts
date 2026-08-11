import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useCryptoStore = defineStore('crypto', () => {
  const derivedKey = ref<CryptoKey | null>(null)
  const isSecureContext = computed(() => !!window.crypto?.subtle)

  function assertCrypto() {
    if (!window.crypto?.subtle) {
      throw new Error('Web Crypto API 不可用。请通过 HTTPS 或 localhost 访问本应用。')
    }
  }

  async function deriveKey(password: string, salt: string): Promise<CryptoKey> {
    assertCrypto()
    const enc = new TextEncoder()
    const keyMaterial = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveKey'])
    const saltBytes = Uint8Array.from(atob(salt), c => c.charCodeAt(0))
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt: saltBytes, iterations: 100000, hash: 'SHA-256' },
      keyMaterial,
      { name: 'AES-GCM', length: 256 },
      true,
      ['encrypt', 'decrypt'],
    )
  }

  async function decrypt(encryptedBase64: string, iv: string, key: CryptoKey): Promise<string> {
    const ct = Uint8Array.from(atob(encryptedBase64), c => c.charCodeAt(0))
    const ivBytes = Uint8Array.from(atob(iv), c => c.charCodeAt(0))
    const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: ivBytes }, key, ct)
    return new TextDecoder().decode(plain)
  }

  async function encrypt(plaintext: string, key: CryptoKey): Promise<{ encrypted: string; iv: string }> {
    const enc = new TextEncoder()
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, enc.encode(plaintext))
    return {
      encrypted: btoa(String.fromCharCode(...new Uint8Array(ct))),
      iv: btoa(String.fromCharCode(...iv)),
    }
  }

  async function unlock(password: string, salt: string, iv: string, encryptedBlob: string): Promise<any> {
    const key = await deriveKey(password, salt)
    derivedKey.value = key
    const rawKey = await crypto.subtle.exportKey('raw', key)
    sessionStorage.setItem('derived_key', btoa(String.fromCharCode(...new Uint8Array(rawKey))))
    localStorage.setItem('encrypted_blob', encryptedBlob)
    localStorage.setItem('salt', salt)
    localStorage.setItem('iv', iv)
    const decrypted = await decrypt(encryptedBlob, iv, key)
    return JSON.parse(decrypted)
  }

  async function unlockWithBlobKey(blobKeyBase64: string, salt: string, iv: string, encryptedBlob: string): Promise<any> {
    const rawKey = Uint8Array.from(atob(blobKeyBase64), c => c.charCodeAt(0))
    const key = await crypto.subtle.importKey('raw', rawKey, { name: 'AES-GCM', length: 256 }, true, ['encrypt', 'decrypt'])
    derivedKey.value = key
    sessionStorage.setItem('derived_key', blobKeyBase64)
    localStorage.setItem('encrypted_blob', encryptedBlob)
    localStorage.setItem('salt', salt)
    localStorage.setItem('iv', iv)
    const decrypted = await decrypt(encryptedBlob, iv, key)
    return JSON.parse(decrypted)
  }

  async function tryRestore(): Promise<any | null> {
    const cachedKey = sessionStorage.getItem('derived_key')
    const blob = localStorage.getItem('encrypted_blob')
    const ivVal = localStorage.getItem('iv')
    if (!cachedKey || !blob || !ivVal) return null
    try {
      const rawKey = Uint8Array.from(atob(cachedKey), c => c.charCodeAt(0))
      const key = await crypto.subtle.importKey('raw', rawKey, { name: 'AES-GCM', length: 256 }, true, ['encrypt', 'decrypt'])
      derivedKey.value = key
      const decrypted = await decrypt(blob, ivVal, key)
      return JSON.parse(decrypted)
    } catch {
      return null
    }
  }

  async function encryptData(data: any): Promise<{ encrypted: string; iv: string }> {
    if (!derivedKey.value) throw new Error('Not unlocked')
    return encrypt(JSON.stringify(data), derivedKey.value)
  }

  async function exportBlobKey(): Promise<string> {
    if (!derivedKey.value) throw new Error('Not unlocked')
    const rawKey = await crypto.subtle.exportKey('raw', derivedKey.value)
    return btoa(String.fromCharCode(...new Uint8Array(rawKey)))
  }

  async function createEmptyBlob(password: string): Promise<{ salt: string; iv: string; encrypted: string }> {
    assertCrypto()
    const saltBytes = crypto.getRandomValues(new Uint8Array(16))
    const salt = btoa(String.fromCharCode(...saltBytes))
    const key = await deriveKey(password, salt)
    const emptyBlob = { api_keys: {}, custom_providers: [], characters: [], world_books: [] }
    const { encrypted, iv } = await encrypt(JSON.stringify(emptyBlob), key)
    return { salt, iv, encrypted }
  }

  return { derivedKey, deriveKey, decrypt, encrypt, unlock, unlockWithBlobKey, tryRestore, encryptData, exportBlobKey, createEmptyBlob, isSecureContext }
})
