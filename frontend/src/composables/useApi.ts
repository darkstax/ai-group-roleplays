import { useAuthStore } from '../stores/auth'

export type RequestOptions = RequestInit & {
  /** 设为 false 可跳过 401 自动登出，由调用方自行处理 */
  autoLogout?: boolean
  /** 设为 true 跳过自动 refresh（防止 refresh 请求自身循环） */
  skipRefresh?: boolean
}

/** Guard against concurrent refresh attempts */
let refreshPromise: Promise<boolean> | null = null

function formatApiError(payload: unknown, fallback: string): string {
  const detail = payload && typeof payload === 'object' && 'detail' in payload
    ? (payload as { detail?: unknown }).detail
    : payload

  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) => {
      if (typeof item === 'string' && item.trim()) return [item]
      if (item && typeof item === 'object' && 'msg' in item && typeof item.msg === 'string') {
        return [item.msg]
      }
      return []
    })
    if (messages.length) return messages.join('; ')
  }
  if (detail && typeof detail === 'object' && 'msg' in detail && typeof detail.msg === 'string') {
    return detail.msg
  }
  return fallback
}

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
    if (data.refresh_token) {
      auth.setRefreshToken(data.refresh_token)
    }
    return true
  } catch {
    return false
  }
}

export function useApi() {
  const auth = useAuthStore()

  async function logout() {
    const refreshToken = auth.refreshToken
    if (refreshToken) {
      await fetch('/api/auth/logout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      }).catch(() => {})
    }
    auth.logout()
  }

  async function rawRequest(path: string, options: RequestOptions = {}): Promise<Response> {
    const { autoLogout = true, skipRefresh = false, ...fetchOptions } = options
    const headers = new Headers(fetchOptions.headers)
    if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
    if (auth.token) {
      headers.set('Authorization', `Bearer ${auth.token}`)
    }
    const resp = await fetch(`/api${path}`, { ...fetchOptions, headers })

    // On 401: try silent refresh, then retry once
    if (resp.status === 401 && !skipRefresh && auth.refreshToken) {
      if (!refreshPromise) {
        const pending = tryRefreshToken(auth)
        refreshPromise = pending
        void pending.finally(() => {
          if (refreshPromise === pending) refreshPromise = null
        })
      }
      const refreshed = await refreshPromise
      if (refreshed) {
        headers.set('Authorization', `Bearer ${auth.token}`)
        const retryResp = await fetch(`/api${path}`, { ...fetchOptions, headers })
        if (retryResp.status !== 401) return retryResp
      }
    }

    if (resp.status === 401 && autoLogout) {
      await logout()
      window.location.href = '/login'
      throw new Error('登录已过期，请重新登录')
    }
    return resp
  }

  async function request(path: string, options: RequestOptions = {}) {
    const resp = await rawRequest(path, options)
    if (!resp.ok) {
      const fallback = resp.statusText || `Request failed (${resp.status})`
      const body = await resp.text().catch(() => '')
      if (!body) throw new Error(fallback)
      let payload: unknown
      try {
        payload = JSON.parse(body)
      } catch {
        const plainText = body.trim()
        throw new Error(plainText && !plainText.startsWith('<') ? plainText : fallback)
      }
      throw new Error(formatApiError(payload, fallback))
    }
    return resp.json()
  }

  return { request, rawRequest, logout }
}
