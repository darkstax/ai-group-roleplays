/**
 * Decode JWT payload (no verification, just base64 decode).
 * Used to read auth_method from the stored token.
 */
export function decodeJwtPayload(token: string): Record<string, any> | null {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return null
    const payload = parts[1].replace(/-/g, '+').replace(/_/g, '/')
    const paddedPayload = payload.padEnd(Math.ceil(payload.length / 4) * 4, '=')
    const decoded = atob(paddedPayload)
    return JSON.parse(decoded)
  } catch {
    return null
  }
}

export function getAuthMethod(): string {
  const token = sessionStorage.getItem('jwt')
  if (!token) return 'password'
  const payload = decodeJwtPayload(token)
  return payload?.auth_method || 'password'
}
