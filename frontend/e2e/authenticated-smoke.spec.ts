import { expect, test } from '@playwright/test'
import {
  collectRuntimeErrors,
  installAuthenticatedSession,
} from './support/authenticated'

test.describe.configure({ mode: 'serial' })

const userRoutes = [
  { path: '/', text: '最近房间' },
  { path: '/rooms', text: '房间管理' },
  { path: '/library/characters', text: '角色卡管理' },
  { path: '/library/worldbooks', text: '世界书管理' },
  { path: '/providers', text: '无匹配服务商' },
  { path: '/settings/account', text: '账户信息' },
  { path: '/rooms/1', text: 'Smoke Room' },
  { path: '/rooms/1/settings', text: '基础设置' },
]

test('authenticated user routes load with encrypted state and authorization', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  const fixture = await installAuthenticatedSession(page)

  for (const route of userRoutes) {
    await page.goto(route.path)
    await expect(page.getByText(route.text, { exact: false }).first()).toBeVisible()
  }

  expect(runtimeErrors).toEqual([])
  expect(fixture.authorizationHeaders.length).toBeGreaterThan(0)
  expect(fixture.authorizationHeaders.every((header) => header === `Bearer ${fixture.accessToken}`)).toBe(true)
})

test('admin routes load for an authenticated admin', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  await installAuthenticatedSession(page, { role: 'admin' })

  await page.goto('/admin/invites')
  await expect(page.getByRole('heading', { name: '邀请码管理' })).toBeVisible()
  await page.goto('/admin/users')
  await expect(page.getByRole('heading', { name: '用户管理' })).toBeVisible()

  expect(runtimeErrors).toEqual([])
})

test('password-only admin is guided to configure a second elevation method', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  await installAuthenticatedSession(page, {
    role: 'admin',
    authMethod: 'password',
    requireElevation: true,
  })

  await page.goto('/admin/users')
  const dialog = page.getByRole('dialog', { name: '需要提权认证' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('尚未配置可用于提权的其他认证方式', { exact: true })).toBeVisible()
  await expect(dialog.getByRole('radio')).toHaveCount(0)
  await dialog.getByRole('button', { name: '前往个人设置' }).click()
  await expect(page).toHaveURL(/\/settings\/account$/)
  await expect(page.getByText('账户信息', { exact: true })).toBeVisible()
  expect(runtimeErrors).toEqual([])
})

test('incomplete encrypted session is rejected and cleared', async ({ page }) => {
  await page.goto('/login')
  await page.evaluate(() => {
    sessionStorage.setItem('jwt', 'incomplete-access-token')
    sessionStorage.setItem('role', 'user')
    localStorage.setItem('refresh_token', 'incomplete-refresh-token')
    localStorage.setItem('encrypted_blob', 'not-enough-without-a-key')
  })

  await page.goto('/rooms')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'AI Group Roleplays' })).toBeVisible()
  const storage = await page.evaluate(() => ({
    token: sessionStorage.getItem('jwt'),
    refreshToken: localStorage.getItem('refresh_token'),
    encryptedBlob: localStorage.getItem('encrypted_blob'),
  }))
  expect(storage).toEqual({ token: null, refreshToken: null, encryptedBlob: null })
})

test('authenticated core routes do not overflow a 390px viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const runtimeErrors = collectRuntimeErrors(page)
  await installAuthenticatedSession(page)

  for (const route of userRoutes) {
    await page.goto(route.path)
    await expect(page.getByText(route.text, { exact: false }).first()).toBeVisible()
    const width = await page.evaluate(() => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
    }))
    expect(width.document, `${route.path} document width`).toBeLessThanOrEqual(width.viewport)
    expect(width.body, `${route.path} body width`).toBeLessThanOrEqual(width.viewport)
  }

  expect(runtimeErrors).toEqual([])
})
