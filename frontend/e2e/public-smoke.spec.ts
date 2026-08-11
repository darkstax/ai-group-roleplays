import { expect, test, type Page } from '@playwright/test'

function collectRuntimeErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  return errors
}

test('public routes load without runtime errors', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  await page.route('**/api/setup/status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"setup_complete":false}' }),
  )

  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'AI Group Roleplays' })).toBeVisible()
  await page.goto('/register')
  await expect(page.getByRole('heading', { name: '注册' })).toBeVisible()
  await page.goto('/setup?token=smoke-token')
  await expect(page.getByRole('heading', { name: '首次管理员设置' })).toBeVisible()

  expect(runtimeErrors).toEqual([])
})

test('invalid login preserves input and shows the backend detail', async ({ page }) => {
  await page.route('**/api/auth/login', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: '{"detail":"Invalid credentials"}' }),
  )
  await page.goto('/login')

  const username = page.getByRole('textbox', { name: '用户名' })
  const password = page.getByRole('textbox', { name: '密码' })
  await username.fill('missing-user')
  await password.fill('wrong-password')
  await page.getByRole('button', { name: '登录', exact: true }).click()

  await expect(page).toHaveURL(/\/login$/)
  await expect(username).toHaveValue('missing-user')
  await expect(password).toHaveValue('wrong-password')
  await expect(page.getByText('Invalid credentials', { exact: true })).toBeVisible()
})

test('registration sends one request and keeps the form on rejection', async ({ page }) => {
  let requestCount = 0
  await page.route('**/api/auth/register', (route) => {
    requestCount += 1
    return route.fulfill({ status: 400, contentType: 'application/json', body: '{"detail":"Invalid invite code"}' })
  })
  await page.goto('/register')

  await page.getByRole('textbox', { name: '邀请码' }).fill('invalid-invite')
  await page.getByRole('textbox', { name: '用户名' }).fill('new-user')
  await page.getByRole('textbox', { name: '密码' }).fill('password123')
  await page.getByRole('button', { name: '注册', exact: true }).click()

  await expect(page.getByText('Invalid invite code', { exact: true })).toBeVisible()
  expect(requestCount).toBe(1)
  await expect(page.getByRole('textbox', { name: '用户名' })).toHaveValue('new-user')
})

test('successful registration stores the refresh token for session rotation', async ({ page }) => {
  await page.route('**/api/auth/register', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ token: 'registered-access', refresh_token: 'registered-refresh', user_id: 1 }),
    }),
  )
  await page.route('**/api/rooms', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  )
  await page.route('**/api/characters', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  )
  await page.route('**/api/worldbooks', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  )
  await page.route('**/api/providers', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"providers":[]}' }),
  )
  await page.goto('/register')

  await page.getByRole('textbox', { name: '邀请码' }).fill('valid-invite')
  await page.getByRole('textbox', { name: '用户名' }).fill('registered-user')
  await page.getByRole('textbox', { name: '密码' }).fill('password123')
  await page.getByRole('button', { name: '注册', exact: true }).click()

  await expect(page).toHaveURL(/\/$/)
  expect(await page.evaluate(() => localStorage.getItem('refresh_token'))).toBe('registered-refresh')
})

test('registration rejects a short password before deriving keys or sending a request', async ({ page }) => {
  let requestCount = 0
  await page.route('**/api/auth/register', (route) => {
    requestCount += 1
    return route.abort()
  })
  await page.goto('/register')

  await page.getByRole('textbox', { name: '邀请码' }).fill('invite')
  await page.getByRole('textbox', { name: '用户名' }).fill('new-user')
  await page.getByRole('textbox', { name: '密码' }).fill('short')
  await page.getByRole('button', { name: '注册', exact: true }).click()

  await expect(page.getByText('密码长度必须为 8–128 个字符', { exact: true })).toBeVisible()
  expect(requestCount).toBe(0)
})

test('structured API validation errors remain readable', async ({ page }) => {
  await page.route('**/api/auth/register', (route) =>
    route.fulfill({
      status: 422,
      contentType: 'application/json',
      body: JSON.stringify({ detail: [{ type: 'string_too_short', loc: ['body', 'username'], msg: 'Username is too short' }] }),
    }),
  )
  await page.goto('/register')

  await page.getByRole('textbox', { name: '邀请码' }).fill('invite')
  await page.getByRole('textbox', { name: '用户名' }).fill('ab')
  await page.getByRole('textbox', { name: '密码' }).fill('password123')
  await page.getByRole('button', { name: '注册', exact: true }).click()

  await expect(page.getByText('Username is too short', { exact: true })).toBeVisible()
})

test('account recovery explains its data boundary and rejects invalid password lengths locally', async ({ page }) => {
  let requestCount = 0
  await page.route('**/api/auth/recovery', (route) => {
    requestCount += 1
    return route.abort()
  })
  await page.goto('/login')
  await page.getByRole('link', { name: '忘记密码？' }).click()

  const recoveryDialog = page.getByRole('dialog', { name: '恢复密钥重置' })
  await expect(recoveryDialog.getByText(/删除原有房间和消息/)).toBeVisible()
  await expect(recoveryDialog.getByText(/角色卡与世界书素材仍会保留/)).toBeVisible()
  await recoveryDialog.getByPlaceholder('输入用户名').fill('recovering-user')
  await recoveryDialog.getByPlaceholder('输入恢复密钥').fill('recovery-key')

  const newPassword = recoveryDialog.getByPlaceholder('设置新密码')
  await newPassword.fill('short')
  await recoveryDialog.getByRole('button', { name: '重置密码', exact: true }).click()
  await expect(page.getByText('新密码长度必须为 8–128 个字符', { exact: true })).toBeVisible()

  await newPassword.fill('x'.repeat(129))
  await recoveryDialog.getByRole('button', { name: '重置密码', exact: true }).click()
  await expect(page.getByText('新密码长度必须为 8–128 个字符', { exact: true }).last()).toBeVisible()
  expect(requestCount).toBe(0)
})

test('setup rejection stays on the setup form', async ({ page }) => {
  let requestCount = 0
  await page.route('**/api/setup/status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"setup_complete":false}' }),
  )
  await page.route('**/api/setup/init', (route) => {
    requestCount += 1
    return route.fulfill({ status: 403, contentType: 'application/json', body: '{"detail":"Invalid setup token"}' })
  })
  await page.goto('/setup?token=invalid-token')

  await page.getByRole('textbox', { name: '用户名' }).fill('admin-user')
  await page.getByRole('textbox', { name: '密码' }).fill('password123')
  await page.getByRole('button', { name: '创建管理员', exact: true }).click()

  await expect(page.getByText('Invalid setup token', { exact: true })).toBeVisible()
  expect(requestCount).toBe(1)
  await expect(page).toHaveURL(/\/setup\?token=invalid-token$/)
})

test('setup rejects a short password before sending a request', async ({ page }) => {
  let requestCount = 0
  await page.route('**/api/setup/status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"setup_complete":false}' }),
  )
  await page.route('**/api/setup/init', (route) => {
    requestCount += 1
    return route.abort()
  })
  await page.goto('/setup?token=setup-token')

  await page.getByRole('textbox', { name: '用户名' }).fill('admin-user')
  await page.getByRole('textbox', { name: '密码' }).fill('short')
  await page.getByRole('button', { name: '创建管理员', exact: true }).click()

  await expect(page.getByText('密码长度必须为 8–128 个字符', { exact: true })).toBeVisible()
  expect(requestCount).toBe(0)
})

test('login remains within a 390px mobile viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/login')

  const layout = await page.evaluate(() => ({
    viewportWidth: window.innerWidth,
    documentWidth: document.documentElement.scrollWidth,
    bodyWidth: document.body.scrollWidth,
  }))
  expect(layout.documentWidth).toBeLessThanOrEqual(layout.viewportWidth)
  expect(layout.bodyWidth).toBeLessThanOrEqual(layout.viewportWidth)
})
