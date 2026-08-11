import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(sessionStorage.getItem('jwt'))
  const refreshToken = ref<string | null>(localStorage.getItem('refresh_token'))
  const role = ref<string | null>(sessionStorage.getItem('role'))

  function setAuth(t: string, r: string, rt?: string) {
    token.value = t
    role.value = r
    sessionStorage.setItem('jwt', t)
    sessionStorage.setItem('role', r)
    if (rt) {
      refreshToken.value = rt
      localStorage.setItem('refresh_token', rt)
    }
  }

  /** Update only the access token (after a silent refresh). */
  function setToken(t: string) {
    token.value = t
    sessionStorage.setItem('jwt', t)
  }

  function setRefreshToken(rt: string) {
    refreshToken.value = rt
    localStorage.setItem('refresh_token', rt)
  }

  function logout() {
    token.value = null
    refreshToken.value = null
    role.value = null
    sessionStorage.removeItem('jwt')
    sessionStorage.removeItem('role')
    sessionStorage.removeItem('derived_key')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('encrypted_blob')
    localStorage.removeItem('salt')
    localStorage.removeItem('iv')
  }

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => role.value === 'admin')

  return { token, refreshToken, role, setAuth, setToken, setRefreshToken, logout, isLoggedIn, isAdmin }
})
