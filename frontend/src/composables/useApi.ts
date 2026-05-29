import { useAuthStore } from '../stores/auth'

export function useApi() {
  const auth = useAuthStore()

  async function request(path: string, options: RequestInit = {}) {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string> || {}),
    }
    if (auth.token) {
      headers['Authorization'] = `Bearer ${auth.token}`
    }
    const resp = await fetch(`/api${path}`, { ...options, headers })
    if (resp.status === 401) {
      auth.logout()
      window.location.href = '/login'
      throw new Error('Unauthorized')
    }
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ detail: resp.statusText }))
      throw new Error(err.detail || 'Request failed')
    }
    return resp.json()
  }

  return { request }
}
