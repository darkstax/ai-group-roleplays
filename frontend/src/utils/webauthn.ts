/**
 * WebAuthn helpers — thin wrappers around the browser Credential Management API.
 * All base64url encoding/decoding follows the WebAuthn spec (no padding).
 */

function base64urlToBuffer(base64url: string): ArrayBuffer {
  if (typeof base64url !== 'string' || !base64url) {
    throw new Error('Invalid base64url input')
  }
  const padded = base64url.replace(/-/g, '+').replace(/_/g, '/')
  const pad = padded.length % 4 === 0 ? '' : '='.repeat(4 - (padded.length % 4))
  const binary = atob(padded + pad)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
  return bytes.buffer
}

function bufferToBase64url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer)
  let binary = ''
  for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i])
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '')
}

function transformCredentialForServer(cred: any): any {
  return {
    id: cred.id,
    rawId: bufferToBase64url(cred.rawId),
    type: cred.type,
    response: {
      clientDataJSON: bufferToBase64url(cred.response.clientDataJSON),
      attestationObject: cred.response.attestationObject
        ? bufferToBase64url(cred.response.attestationObject)
        : undefined,
      authenticatorData: cred.response.authenticatorData
        ? bufferToBase64url(cred.response.authenticatorData)
        : undefined,
      signature: cred.response.signature
        ? bufferToBase64url(cred.response.signature)
        : undefined,
      userHandle: cred.response.userHandle
        ? bufferToBase64url(cred.response.userHandle)
        : undefined,
    },
  }
}

function transformOptionsFromServer(options: any): any {
  const result = { ...options }
  if (options.challenge) {
    result.challenge = base64urlToBuffer(options.challenge)
  }
  if (options.user?.id) {
    result.user = { ...options.user, id: base64urlToBuffer(options.user.id) }
  }
  if (options.allowCredentials) {
    result.allowCredentials = options.allowCredentials.map((c: any) => ({
      ...c,
      id: base64urlToBuffer(c.id),
    }))
  }
  if (options.excludeCredentials) {
    result.excludeCredentials = options.excludeCredentials.map((c: any) => ({
      ...c,
      id: base64urlToBuffer(c.id),
    }))
  }
  return result
}

/**
 * Register a new passkey for the current user.
 * @param optionsFromServer - JSON options from POST /auth/passkey/register/options
 * @returns Credential response ready to send to the server
 */
export async function registerPasskey(optionsFromServer: any): Promise<any> {
  const options = transformOptionsFromServer(optionsFromServer)
  const cred = await navigator.credentials.create({ publicKey: options })
  if (!cred) throw new Error('Passkey 注册被取消')
  return transformCredentialForServer(cred)
}

/**
 * Authenticate with a passkey.
 * @param optionsFromServer - JSON options from POST /auth/passkey/login/options
 * @returns Credential response ready to send to the server
 */
export async function loginWithPasskey(optionsFromServer: any): Promise<any> {
  const options = transformOptionsFromServer(optionsFromServer)
  const cred = await navigator.credentials.get({ publicKey: options })
  if (!cred) throw new Error('Passkey 登录被取消')
  return transformCredentialForServer(cred)
}
