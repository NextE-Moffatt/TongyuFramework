import { apiClient, bearerConfig } from './client'

export interface Expert {
  id: string
  name: string
  enabled: boolean
  scope: 'public' | 'private'
}

export interface ExpertTeam {
  id: string
  name: string
  members: string[]
}

export type ExpertSelection = Expert | ExpertTeam

export async function listExperts(accessToken: string) {
  const { data } = await apiClient.get<{ items: Expert[] }>('/agents', bearerConfig(accessToken))
  return data.items
}

export async function getExpertCatalog(accessToken: string) {
  const { data } = await apiClient.get<{ experts: Expert[]; teams: ExpertTeam[] }>(
    '/workbench/capabilities', bearerConfig(accessToken),
  )
  return data
}

interface ExpertTask {
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'interrupted'
  result?: string
}

export async function runExpertTask(accessToken: string, expert: ExpertSelection, instruction: string, signal: AbortSignal) {
  const auth = bearerConfig(accessToken)
  signal.throwIfAborted()
  const target = 'members' in expert ? { team_id: expert.id } : { employee_id: expert.id }
  // Keep the submit response so any accepted task can be cancelled even if the user stops immediately.
  const { data } = await apiClient.post<{ task_id: string }>(
    '/workbench/jobs', { ...target, instruction }, auth,
  )
  const path = `/tasks/${encodeURIComponent(data.task_id)}`
  const cancel = () => { void apiClient.post(`${path}/cancel`, undefined, auth).catch(() => undefined) }
  signal.addEventListener('abort', cancel, { once: true })
  try {
    if (signal.aborted) {
      cancel()
      signal.throwIfAborted()
    }
    const deadline = Date.now() + 120_000
    while (Date.now() < deadline) {
      const { data: task } = await apiClient.get<ExpertTask>(path, { ...auth, signal })
      if (task.status === 'succeeded') return task.result ?? ''
      if (task.status !== 'queued' && task.status !== 'running') throw new Error('Expert task failed')
      await new Promise<void>(resolve => setTimeout(resolve, 500))
      signal.throwIfAborted()
    }
    cancel()
    throw new Error('Expert task timed out')
  } finally {
    signal.removeEventListener('abort', cancel)
  }
}
