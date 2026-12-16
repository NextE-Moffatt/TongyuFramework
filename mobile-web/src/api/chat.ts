import { apiClient, bearerConfig } from './client'

export interface ChatSession {
  id: string
  title: string
  turns: number
}

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export async function listChatSessions(accessToken: string, signal: AbortSignal) {
  const { data } = await apiClient.get<{ items: ChatSession[] }>('/sessions', {
    ...bearerConfig(accessToken), signal,
  })
  return data.items.filter(session => session.turns > 0)
}

export async function getChatMessages(accessToken: string, sessionId: string, signal: AbortSignal) {
  const { data } = await apiClient.get<{ messages: ChatMessage[] }>(`/sessions/${encodeURIComponent(sessionId)}`, {
    ...bearerConfig(accessToken), signal,
  })
  return data.messages
}

export async function deleteChatSession(accessToken: string, sessionId: string) {
  await apiClient.delete(`/sessions/${encodeURIComponent(sessionId)}`, {
    ...bearerConfig(accessToken),
    validateStatus: status => (status >= 200 && status < 300) || status === 404,
  })
}

export async function createChatSession(accessToken: string, title: string, signal: AbortSignal) {
  const { data } = await apiClient.post<{ session_id: string }>(
    '/sessions', { title: Array.from(title).slice(0, 200).join('') }, { ...bearerConfig(accessToken), signal },
  )
  return data.session_id
}

export async function streamChat(
  accessToken: string,
  sessionId: string,
  message: string,
  signal: AbortSignal,
  onDelta: (text: string) => void,
) {
  const { data, headers } = await apiClient.post<ReadableStream<BufferSource>>(
    '/chat/stream', { session_id: sessionId, message }, {
      ...bearerConfig(accessToken),
      adapter: 'fetch',
      responseType: 'stream',
      timeout: 120_000,
      signal,
    },
  )
  if (!String(headers['content-type']).startsWith('text/event-stream')) {
    await data.cancel()
    throw new Error('Expected an SSE response')
  }

  const reader = data.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) throw new Error('Chat stream ended before completion')

      // Brain sends one JSON data line per SSE event. A network chunk can split that line.
      const lines = (pending + value).split('\n')
      pending = lines.pop() ?? ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const event = JSON.parse(line.slice(5)) as { type: string; text?: string }
        if (event.type === 'done') return
        if (event.type === 'error') throw new Error('Brain failed to generate a reply')
        if (event.type === 'delta' && typeof event.text === 'string') onDelta(event.text)
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}
