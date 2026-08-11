export type SSEMessage = {
  event: string
  data: string
}

function parseEventBlock(block: string): SSEMessage | null {
  let event = 'message'
  const data: string[] = []

  for (const line of block.split(/\r?\n/)) {
    if (!line || line.startsWith(':')) continue
    const separator = line.indexOf(':')
    const field = separator === -1 ? line : line.slice(0, separator)
    let value = separator === -1 ? '' : line.slice(separator + 1)
    if (value.startsWith(' ')) value = value.slice(1)

    if (field === 'event') event = value
    if (field === 'data') data.push(value)
  }

  if (data.length === 0) return null
  return { event, data: data.join('\n') }
}

export async function* readSSE(
  stream: ReadableStream<Uint8Array> | null,
): AsyncGenerator<SSEMessage> {
  if (!stream) return

  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let reachedEnd = false

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        reachedEnd = true
        break
      }
      buffer += decoder.decode(value, { stream: true })

      let boundary = /\r?\n\r?\n/.exec(buffer)
      while (boundary) {
        const block = buffer.slice(0, boundary.index)
        buffer = buffer.slice(boundary.index + boundary[0].length)
        const message = parseEventBlock(block)
        if (message) yield message
        boundary = /\r?\n\r?\n/.exec(buffer)
      }
    }

    buffer += decoder.decode()
    if (buffer.trim()) {
      const message = parseEventBlock(buffer)
      if (message) yield message
    }
  } finally {
    if (!reachedEnd) await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
