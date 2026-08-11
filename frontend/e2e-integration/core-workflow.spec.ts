import { expect, test, type Page } from '@playwright/test'
import { createHmac } from 'node:crypto'

function collectRuntimeErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  return errors
}

function decodeBase32(value: string): Buffer {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  let bits = ''
  for (const character of value.replace(/=+$/, '').toUpperCase()) {
    const index = alphabet.indexOf(character)
    if (index < 0) throw new Error('Invalid base32 TOTP secret')
    bits += index.toString(2).padStart(5, '0')
  }
  const bytes: number[] = []
  for (let offset = 0; offset + 8 <= bits.length; offset += 8) {
    bytes.push(Number.parseInt(bits.slice(offset, offset + 8), 2))
  }
  return Buffer.from(bytes)
}

function currentTotpCode(secret: string): string {
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)))
  const digest = createHmac('sha1', decodeBase32(secret)).update(counter).digest()
  const offset = digest[digest.length - 1] & 0x0f
  const binary = ((digest[offset] & 0x7f) << 24)
    | ((digest[offset + 1] & 0xff) << 16)
    | ((digest[offset + 2] & 0xff) << 8)
    | (digest[offset + 3] & 0xff)
  return (binary % 1_000_000).toString().padStart(6, '0')
}

async function apiGet(page: Page, path: string) {
  return page.evaluate(async (apiPath) => {
    const response = await fetch(`/api${apiPath}`, {
      headers: { Authorization: `Bearer ${sessionStorage.getItem('jwt')}` },
    })
    return { status: response.status, body: await response.json() }
  }, path)
}

async function clearBrowserSession(page: Page) {
  await page.evaluate(() => {
    sessionStorage.clear()
    localStorage.clear()
  })
}

async function login(page: Page, password = 'integration-password') {
  await page.goto('/login')
  await page.getByRole('textbox', { name: '用户名' }).fill('integration-admin')
  await page.getByRole('textbox', { name: '密码' }).fill(password)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByText('最近房间', { exact: true })).toBeVisible()
}

test('real backend persists encrypted workflows and enforces account recovery boundaries', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)

  await page.goto('/setup?token=e2e-setup-token')
  await expect(page.getByRole('heading', { name: '首次管理员设置' })).toBeVisible()
  await page.getByRole('textbox', { name: '用户名' }).fill('integration-admin')
  await page.getByRole('textbox', { name: '密码' }).fill('integration-password')
  await page.getByRole('button', { name: '创建管理员', exact: true }).click()
  await expect(page.getByText('管理员创建成功！', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '进入控制台' }).click()
  await expect(page.getByText('最近房间', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => Boolean(localStorage.getItem('refresh_token')))).toBe(true)

  const reusedSetup = await page.evaluate(async () => {
    const response = await fetch('/api/setup/init', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        token: 'e2e-setup-token',
        username: 'second-admin',
        password: 'another-password',
        encrypted_blob: 'unused',
        salt: 'unused',
        iv: 'unused',
      }),
    })
    return { status: response.status, body: await response.json() }
  })
  expect(reusedSetup.status).toBe(400)
  expect(reusedSetup.body.detail).toContain('already been used')

  await clearBrowserSession(page)
  await login(page)
  expect(await page.evaluate(() => Boolean(localStorage.getItem('refresh_token')))).toBe(true)

  await page.goto('/library/characters')
  await page.getByRole('button', { name: '新建角色' }).click()
  const characterDialog = page.getByRole('dialog', { name: '新建角色' })
  await characterDialog.getByPlaceholder('输入角色名称').fill('真实角色')
  await characterDialog.getByPlaceholder('粘贴或输入角色卡 Markdown 内容...').fill(
    '# 真实角色\n这是写入 SQLite 明文素材库的角色卡。',
  )
  await characterDialog.getByRole('button', { name: '创建', exact: true }).click()
  await expect(page.getByText('真实角色', { exact: true }).first()).toBeVisible()

  const characters = await apiGet(page, '/characters')
  expect(characters.status).toBe(200)
  expect(characters.body).toHaveLength(1)
  const characterDetail = await apiGet(page, `/characters/${characters.body[0].id}`)
  expect(characterDetail.body.card_text).toContain('写入 SQLite 明文素材库')
  expect(characterDetail.body.allow_relay).toBe(0)

  await page.goto('/rooms')
  await page.getByRole('button', { name: '新建房间' }).click()
  const roomDialog = page.getByRole('dialog', { name: '新建房间' })
  await roomDialog.getByRole('textbox', { name: '房间名' }).fill('真实加密房间')
  await roomDialog.getByRole('button', { name: '创建', exact: true }).click()
  await expect(page.getByText('真实加密房间', { exact: true })).toBeVisible()

  const rooms = await apiGet(page, '/rooms')
  expect(rooms.body).toHaveLength(1)
  const roomId = rooms.body[0].id
  const rawRoom = await apiGet(page, `/rooms/${roomId}`)
  expect(rawRoom.status).toBe(200)
  expect(rawRoom.body.encrypted_config).not.toContain('角色扮演AI')
  expect(rawRoom.body.config_iv).toBeTruthy()

  await page.goto(`/rooms/${roomId}`)
  await expect(page.getByRole('heading', { name: '真实加密房间' })).toBeVisible()
  await page.getByPlaceholder(/输入消息/).fill('真实持久化消息')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await expect(page.getByText('真实持久化消息', { exact: true })).toBeVisible()
  await expect(page.getByText(/未配置 deepseek 的 API Key/)).toBeVisible()

  const rawMessages = await apiGet(page, `/rooms/${roomId}/messages`)
  expect(rawMessages.status).toBe(200)
  expect(rawMessages.body).toHaveLength(1)
  expect(rawMessages.body[0].role).toBe('user')
  expect(rawMessages.body[0].speaker).toBe('用户')
  expect(rawMessages.body[0].content).not.toContain('真实持久化消息')
  expect(rawMessages.body[0].iv).toBeTruthy()

  await page.reload()
  await expect(page.getByText('真实持久化消息', { exact: true })).toBeVisible()

  await clearBrowserSession(page)
  await login(page)
  await page.goto(`/rooms/${roomId}`)
  await expect(page.getByText('真实持久化消息', { exact: true })).toBeVisible()

  await page.goto('/settings/account')
  await page.getByRole('button', { name: '设置 TOTP' }).click()
  const totpUri = await page.locator('p.font-mono').filter({ hasText: 'otpauth://' }).textContent()
  const totpSecret = new URL(totpUri!).searchParams.get('secret')
  expect(totpSecret).toBeTruthy()
  await page.getByPlaceholder('输入 6 位验证码').fill(currentTotpCode(totpSecret!))
  await page.getByRole('button', { name: '验证并启用' }).click()
  await expect(page.getByText('TOTP 已启用', { exact: true }).first()).toBeVisible()

  await page.goto('/admin/users')
  const elevateDialog = page.getByRole('dialog', { name: '需要提权认证' })
  await expect(elevateDialog).toBeVisible()
  await expect(elevateDialog.getByRole('radio', { name: 'TOTP 验证码' })).toBeChecked()
  await elevateDialog.getByPlaceholder('输入 6 位验证码').fill(currentTotpCode(totpSecret!))
  await elevateDialog.getByRole('button', { name: '验证', exact: true }).click()
  await expect(elevateDialog).toBeHidden()

  const adminRow = page.getByRole('row').filter({ hasText: 'integration-admin' })
  await expect(adminRow).toBeVisible()
  await adminRow.getByRole('button', { name: '生成恢复密钥' }).click()
  const recoveryKeyDialog = page.getByRole('dialog', { name: '恢复密钥', exact: true })
  await expect(recoveryKeyDialog).toBeVisible()
  const recoveryKey = (await recoveryKeyDialog.locator('code').textContent())?.trim()
  expect(recoveryKey).toBeTruthy()

  const oldTokens = await page.evaluate(() => ({
    accessToken: sessionStorage.getItem('jwt'),
    refreshToken: localStorage.getItem('refresh_token'),
  }))
  expect(oldTokens.accessToken).toBeTruthy()
  expect(oldTokens.refreshToken).toBeTruthy()
  await recoveryKeyDialog.getByRole('button', { name: '我已复制，关闭' }).click()

  await clearBrowserSession(page)
  await page.goto('/login')
  await page.getByRole('link', { name: '忘记密码？' }).click()
  const selfRecoveryDialog = page.getByRole('dialog', { name: '恢复密钥重置' })
  await selfRecoveryDialog.getByPlaceholder('输入用户名').fill('integration-admin')
  await selfRecoveryDialog.getByPlaceholder('输入恢复密钥').fill(recoveryKey!)
  await selfRecoveryDialog.getByPlaceholder('设置新密码').fill('integration-recovered-password')
  await selfRecoveryDialog.getByRole('button', { name: '重置密码', exact: true }).click()
  await expect(page.getByText('账户已恢复，请使用新密码登录并重新配置其他登录方式', { exact: true })).toBeVisible()
  await expect(selfRecoveryDialog).toBeHidden()

  const revokedSessions = await page.evaluate(async ({ accessToken, refreshToken }) => {
    const accessResponse = await fetch('/api/users/me', {
      headers: { Authorization: `Bearer ${accessToken}` },
    })
    const refreshResponse = await fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
    return { accessStatus: accessResponse.status, refreshStatus: refreshResponse.status }
  }, oldTokens)
  expect(revokedSessions).toEqual({ accessStatus: 401, refreshStatus: 401 })

  const oldPasswordLogin = await page.evaluate(async () => {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: 'integration-admin', password: 'integration-password' }),
    })
    return response.status
  })
  expect(oldPasswordLogin).toBe(401)

  await page.getByRole('link', { name: '忘记密码？' }).click()
  await selfRecoveryDialog.getByPlaceholder('输入用户名').fill('integration-admin')
  await selfRecoveryDialog.getByPlaceholder('输入恢复密钥').fill(recoveryKey!)
  await selfRecoveryDialog.getByPlaceholder('设置新密码').fill('another-valid-password')
  await selfRecoveryDialog.getByRole('button', { name: '重置密码', exact: true }).click()
  await expect(page.getByText('恢复失败：No recovery key set for this user', { exact: true })).toBeVisible()

  await login(page, 'integration-recovered-password')
  const recoveredRooms = await apiGet(page, '/rooms')
  expect(recoveredRooms).toEqual({ status: 200, body: [] })
  const preservedCharacters = await apiGet(page, '/characters')
  expect(preservedCharacters.status).toBe(200)
  expect(preservedCharacters.body).toHaveLength(1)
  const preservedCharacter = await apiGet(page, `/characters/${preservedCharacters.body[0].id}`)
  expect(preservedCharacter.body.card_text).toContain('写入 SQLite 明文素材库')
  const recoveredUser = await apiGet(page, '/users/me')
  expect(recoveredUser.body.totp_enabled).toBe(false)
  expect(recoveredUser.body.passkey_enabled).toBe(false)
  expect(runtimeErrors).toEqual([])
})
