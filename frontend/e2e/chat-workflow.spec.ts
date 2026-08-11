import { expect, test, type Page } from '@playwright/test'
import {
  collectRuntimeErrors,
  decryptWithSessionKey,
  installAuthenticatedSession,
} from './support/authenticated'

test.describe.configure({ mode: 'serial' })

test('SSE parser handles CRLF, unicode, multiline data, and arbitrary chunks', async ({ page }) => {
  await page.goto('/login')

  const events = await page.evaluate(async () => {
    const modulePath = '/src/utils/sse.ts'
    const { readSSE } = await import(/* @vite-ignore */ modulePath)
    const encoder = new TextEncoder()
    const chunks = [
      'event: tok',
      'en\r\ndata: {"speaker":"角',
      '色","delta":"你',
      '好"}\r\n\r',
      '\nevent: meta\ndata: first\ndata: second\n\n',
      ': keepalive\nevent: done\ndata: {}',
    ]
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
        controller.close()
      },
    })

    const parsed: Array<{ event: string; data: string }> = []
    for await (const event of readSSE(stream)) parsed.push(event)
    return parsed
  })

  expect(events).toEqual([
    { event: 'token', data: '{"speaker":"角色","delta":"你好"}' },
    { event: 'meta', data: 'first\nsecond' },
    { event: 'done', data: '{}' },
  ])
})

test('room creation encrypts its default configuration exactly once', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  const fixture = await installAuthenticatedSession(page)
  let createCount = 0
  let createdBody: { name: string; encrypted_config: string; config_iv: string } | null = null
  let rooms: Array<Record<string, unknown>> = []

  await page.route('**/api/rooms', async (route) => {
    const request = route.request()
    expect(request.headers().authorization).toBe(`Bearer ${fixture.accessToken}`)
    if (request.method() === 'POST') {
      createCount += 1
      createdBody = request.postDataJSON()
      rooms = [{
        id: 2,
        name: createdBody!.name,
        encrypted_config: createdBody!.encrypted_config,
        config_iv: createdBody!.config_iv,
        created_at: '2026-07-15T00:00:00Z',
      }]
      await route.fulfill({ status: 200, json: rooms[0] })
      return
    }
    await route.fulfill({ status: 200, json: rooms })
  })

  await page.goto('/rooms')
  await page.getByRole('button', { name: '新建房间' }).click()
  await page.getByRole('textbox', { name: '房间名' }).fill('Workflow Room')
  await page.getByRole('button', { name: '创建', exact: true }).click()

  await expect(page.getByText('Workflow Room', { exact: true })).toBeVisible()
  expect(createCount).toBe(1)
  expect(createdBody).not.toBeNull()
  expect(createdBody!.encrypted_config).not.toContain('You are')
  const config = JSON.parse(await decryptWithSessionKey(
    page,
    createdBody!.encrypted_config,
    createdBody!.config_iv,
  ))
  expect(config).toEqual({
    system_prompt: '你是一个角色扮演AI，用第一人称说话，禁止OOC。',
    characters: [],
    relay_order: [],
    history_depth: 4,
    auto_relay: true,
  })
  expect(runtimeErrors).toEqual([])
})

test('relay persists completed turns and discards a failed partial turn', async ({ page }) => {
  const runtimeErrors = collectRuntimeErrors(page)
  await installAuthenticatedSession(page, {
    blob: { api_keys: { deepseek: 'request-scoped-secret' } },
    roomConfig: {
      system_prompt: 'Roleplay.',
      character_ids: [7, 8],
      world_book_ids: [],
      relay_order: [7, 8],
      history_depth: 4,
      auto_relay: true,
      provider_id: 'deepseek',
      model: 'deepseek-chat',
      temperature: 0.7,
    },
  })

  const savedMessages: Array<{
    content: string
    iv: string
    speaker: string
    role?: string
  }> = []
  let relayBody: any = null
  let relayApiKey = ''

  await page.route('**/api/characters/*', async (route) => {
    const id = Number(new URL(route.request().url()).pathname.split('/').pop())
    const name = id === 7 ? 'Alice' : 'Bob'
    await route.fulfill({
      status: 200,
      json: { id, name, card_text: `${name} card`, allow_relay: true },
    })
  })
  await page.route('**/api/rooms/1/messages', async (route) => {
    if (route.request().method() === 'POST') {
      const message = route.request().postDataJSON()
      savedMessages.push(message)
      await route.fulfill({ status: 200, json: { id: 100 + savedMessages.length } })
      return
    }
    await route.fulfill({ status: 200, json: [] })
  })
  await page.route('**/api/rooms/1/relay', async (route) => {
    relayApiKey = route.request().headers()['x-api-key'] || ''
    relayBody = route.request().postDataJSON()
    const body = [
      'event: token\r\ndata: {"speaker":"Alice","delta":"完整"}\r\n\r\n',
      'event: token\ndata: {"speaker":"Alice","delta":"回复"}\n\n',
      'event: turn_done\ndata: {"speaker":"Alice"}\n\n',
      'event: token\ndata: {"speaker":"Bob","delta":"不应保留"}\n\n',
      'event: error\ndata: {"speaker":"Bob","error":"provider failed"}\n\n',
    ].join('')
    await route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      body,
    })
  })

  await page.goto('/rooms/1')
  await expect(page.getByRole('heading', { name: 'Smoke Room' })).toBeVisible()
  await page.getByPlaceholder(/输入消息/).fill('用户输入')
  await page.getByRole('button', { name: '发送', exact: true }).click()

  await expect(page.getByText('完整回复', { exact: true })).toBeVisible()
  await expect(page.getByText('Bob 出错: provider failed', { exact: true })).toBeVisible()
  await expect(page.getByText('不应保留', { exact: true })).toHaveCount(0)
  await expect.poll(() => savedMessages.length).toBe(2)

  const decryptedJson = await Promise.all(savedMessages.map((message) =>
    decryptWithSessionKey(page, message.content, message.iv),
  ))
  const decrypted = decryptedJson.map((value) => JSON.parse(value))
  expect(decrypted).toEqual(['用户输入', '完整回复'])
  expect(savedMessages.map((message) => ({ speaker: message.speaker, role: message.role }))).toEqual([
    { speaker: '用户', role: undefined },
    { speaker: 'Alice', role: 'assistant' },
  ])
  expect(relayApiKey).toBe('request-scoped-secret')
  expect(JSON.stringify(relayBody)).not.toContain('request-scoped-secret')
  expect(relayBody.history.at(-1)).toEqual({ role: 'user', speaker: '用户', content: '用户输入' })
  expect(relayBody.config.character_ids).toEqual([7, 8])
  expect(runtimeErrors).toEqual([])
})
