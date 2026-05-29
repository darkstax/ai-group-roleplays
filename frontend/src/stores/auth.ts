import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(sessionStorage.getItem('jwt'))
  const role = ref<string | null>(sessionStorage.getItem('role'))

  function setAuth(t: string, r: string) {
    token.value = t
    role.value = r
    sessionStorage.setItem('jwt', t)
    sessionStorage.setItem('role', r)
  }

  function logout() {
    token.value = null
    role.value = null
    sessionStorage.removeItem('jwt')
    sessionStorage.removeItem('role')
    sessionStorage.removeItem('derived_key')
    localStorage.removeItem('encrypted_blob')
    localStorage.removeItem('salt')
    localStorage.removeItem('iv')
  }

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => role.value === 'admin')

  return { token, role, setAuth, logout, isLoggedIn, isAdmin }
})
