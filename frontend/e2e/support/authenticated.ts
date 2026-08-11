import type { Page, Route } from '@playwright/test'

export type ApiFixture = {
  roomConfig: string
  roomConfigIv: string
  authorizationHeaders: string[]
  accessToken: string
  role: 'user' | 'admin'
  requireElevation: boolean
  elevated: boolean
  totpEnabled: boolean
  passkeyEnabled: boolean
}

export type AuthenticatedSessionOptions = {
  role?: 'user' | 'admin'
  blob?: Record<string, unknown>
  roomConfig?: Record<string, unknown>
  authMethod?: 'password' | 'totp' | 'passkey'
  requireElevation?: boolean
  totpEnabled?: boolean
  passkeyEnabled?: boolean
}

export function collectRuntimeErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  return errors
}

async function fulfillApi(route: Route, fixture: ApiFixture) {
  const request = route.request()
  const path = new URL(request.url()).pathname
  fixture.authorizationHeaders.push(request.headers().authorization || '')

  if (
    fixture.requireElevation
    && !fixture.elevated
    && (path === '/api/admin/invites' || path === '/api/admin/users')
  ) {
    await route.fulfill({
      status: 403,
      contentType: 'application/json',
      body: '{"detail":"Elevated auth required"}',
    })
    return
  }

  let data: unknown = {}
  if (path === '/api/rooms/1') {
    data = {
      id: 1,
      name: 'Smoke Room',
      encrypted_config: fixture.roomConfig,
      config_iv: fixture.roomConfigIv,
      created_at: '2026-07-15T00:00:00Z',
      updated_at: '2026-07-15T00:00:00Z',
    }
  } else if (path === '/api/rooms/1/messages') {
    data = []
  } else if (path === '/api/rooms') {
    data = []
  } else if (path === '/api/characters' || path === '/api/worldbooks') {
    data = []
  } else if (path === '/api/providers') {
    data = { providers: [] }
  } else if (path === '/api/users/me') {
    data = {
      id: 1,
      username: 'smoke-user',
      role: fixture.role,
      totp_enabled: fixture.totpEnabled,
      passkey_enabled: fixture.passkeyEnabled,
      passkey_only_enabled: false,
    }
  } else if (path === '/api/auth/ssh/keys') {
    data = []
  } else if (path === '/api/admin/invites' || path === '/api/admin/users') {
    data = []
  }

  await route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify(data),
  })
}

export async function installAuthenticatedSession(
  page: Page,
  options: AuthenticatedSessionOptions = {},
) {
  const role = options.role ?? 'user'
  const authMethod = options.authMethod ?? 'password'
  const encode = (value: unknown) => Buffer.from(JSON.stringify(value)).toString('base64url')
  const accessToken = `${encode({ alg: 'none', typ: 'JWT' })}.${encode({ auth_method: authMethod })}.signature`
  const fixture: ApiFixture = {
    roomConfig: '',
    roomConfigIv: '',
    authorizationHeaders: [],
    accessToken,
    role,
    requireElevation: options.requireElevation ?? false,
    elevated: false,
    totpEnabled: options.totpEnabled ?? false,
    passkeyEnabled: options.passkeyEnabled ?? false,
  }
  await page.route('**/api/**', (route) => fulfillApi(route, fixture))
  await page.goto('/login')

  const encryptedState = await page.evaluate(async ({ token, sessionRole, blob, roomConfig }) => {
    const keyBytes = new Uint8Array(32).fill(7)
    const blobIv = new Uint8Array(12).fill(1)
    const roomIv = new Uint8Array(12).fill(2)
    const key = await crypto.subtle.importKey('raw', keyBytes, 'AES-GCM', false, ['encrypt'])
    const encoder = new TextEncoder()

    const toBase64 = (bytes: Uint8Array) => {
      let binary = ''
      for (const byte of bytes) binary += String.fromCharCode(byte)
      return btoa(binary)
    }
    const encryptJson = async (value: unknown, iv: Uint8Array) => {
      const ciphertext = await crypto.subtle.encrypt(
        { name: 'AES-GCM', iv },
        key,
        encoder.encode(JSON.stringify(value)),
      )
      return toBase64(new Uint8Array(ciphertext))
    }

    const encryptedBlob = await encryptJson(blob, blobIv)
    const encryptedRoomConfig = await encryptJson(roomConfig, roomIv)

    sessionStorage.setItem('jwt', token)
    sessionStorage.setItem('role', sessionRole)
    sessionStorage.setItem('derived_key', toBase64(keyBytes))
    localStorage.setItem('refresh_token', 'e2e-refresh-token')
    localStorage.setItem('encrypted_blob', encryptedBlob)
    localStorage.setItem('salt', toBase64(new Uint8Array(16).fill(3)))
    localStorage.setItem('iv', toBase64(blobIv))

    return {
      roomConfig: encryptedRoomConfig,
      roomConfigIv: toBase64(roomIv),
    }
  }, {
    token: accessToken,
    sessionRole: role,
    blob: options.blob ?? {},
    roomConfig: options.roomConfig ?? {
      system_prompt: 'You are a roleplay assistant.',
      character_ids: [],
      world_book_ids: [],
      relay_order: [],
      history_depth: 4,
      auto_relay: false,
      provider_id: 'deepseek',
      model: 'deepseek-chat',
      temperature: 0.7,
    },
  })

  fixture.roomConfig = encryptedState.roomConfig
  fixture.roomConfigIv = encryptedState.roomConfigIv
  return fixture
}

export async function decryptWithSessionKey(
  page: Page,
  encrypted: string,
  iv: string,
): Promise<string> {
  return page.evaluate(async ({ ciphertext, initializationVector }) => {
    const fromBase64 = (value: string) => Uint8Array.from(atob(value), (char) => char.charCodeAt(0))
    const key = await crypto.subtle.importKey(
      'raw',
      fromBase64(sessionStorage.getItem('derived_key') || ''),
      { name: 'AES-GCM', length: 256 },
      false,
      ['decrypt'],
    )
    const plaintext = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: fromBase64(initializationVector) },
      key,
      fromBase64(ciphertext),
    )
    return new TextDecoder().decode(plaintext)
  }, { ciphertext: encrypted, initializationVector: iv })
}
