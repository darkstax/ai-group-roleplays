import { useAuthStore } from '../stores/auth'

export type RequestOptions = RequestInit & {
  /** 设为 false 可跳过 401 自动登出，由调用方自行处理 */
  autoLogout?: boolean
  /** 设为 true 跳过自动 refresh（防止 refresh 请求自身循环） */
  skipRefresh?: boolean
}

/** Guard against concurrent refresh attempts */
let refreshPromise: Promise<boolean> | null = null

async function tryRefreshToken(auth: ReturnType<typeof useAuthStore>): Promise<boolean> {
  if (!auth.refreshToken) return false
  try {
    const resp = await fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: auth.refreshToken }),
    })
    if (!resp.ok) return false
    const data = await resp.json()
    auth.setToken(data.token)
    return true
  } catch {
    return false
  }
}

export function useApi() {
  const auth = useAuthStore()

  async function request(path: string, options: RequestOptions = {}) {
    const { autoLogout = true, skipRefresh = false, ...fetchOptions } = options
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(fetchOptions.headers as Record<string, string> || {}),
    }
    if (auth.token) {
      headers['Authorization'] = `Bearer ${auth.token}`
    }
    const resp = await fetch(`/api${path}`, { ...fetchOptions, headers })

    // On 401: try silent refresh, then retry once
    if (resp.status === 401 && !skipRefresh && auth.refreshToken) {
      if (!refreshPromise) {
        refreshPromise = tryRefreshToken(auth)
      }
      const refreshed = await refreshPromise
      refreshPromise = null
      if (refreshed) {
        // Retry original request with new token
        headers['Authorization'] = `Bearer ${auth.token}`
        const retryResp = await fetch(`/api${path}`, { ...fetchOptions, headers })
        if (retryResp.ok) return retryResp.json()
        // If retry also fails, fall through to logout
      }
    }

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
