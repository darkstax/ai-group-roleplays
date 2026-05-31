import { useAuthStore } from '../stores/auth'

export type RequestOptions = RequestInit & {
  /** 设为 false 可跳过 401 自动登出，由调用方自行处理 */
  autoLogout?: boolean
}

export function useApi() {
  const auth = useAuthStore()

  async function request(path: string, options: RequestOptions = {}) {
    const { autoLogout = true, ...fetchOptions } = options
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(fetchOptions.headers as Record<string, string> || {}),
    }
    if (auth.token) {
      headers['Authorization'] = `Bearer ${auth.token}`
    }
    const resp = await fetch(`/api${path}`, { ...fetchOptions, headers })
    if (resp.status === 401) {
      if (autoLogout) {
        auth.logout()
        window.location.href = '/login'
      }
      throw new Error('登录已过期，请重新登录')
    }
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ detail: resp.statusText }))
      throw new Error(err.detail || 'Request failed')
    }
    return resp.json()
  }

  return { request }
}
