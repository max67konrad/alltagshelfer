import type {
  Note,
  ProjectDecision,
} from './types'

const API_BASE = '/api'

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    let message = `HTTP ${response.status}`
    try {
      const body = await response.json()
      if (body.detail) message = body.detail
    } catch {
      // Ignore non-JSON bodies.
    }
    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export function getNotes(
  projectId?: number,
  scope: 'all' | 'personal' = 'all',
): Promise<Note[]> {
  const params = new URLSearchParams()
  if (projectId !== undefined) params.set('project_id', String(projectId))
  if (scope !== 'all') params.set('scope', scope)
  const suffix = params.toString() ? `?${params.toString()}` : ''
  return request<Note[]>(`/notes${suffix}`)
}

export function getNote(noteId: number): Promise<Note> {
  return request<Note>(`/notes/${noteId}`)
}

export function createNote(
  payload: {
    title: string
    content?: string
    project_id?: number | null
    is_pinned?: boolean
  },
): Promise<Note> {
  return request<Note>('/notes', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateNote(
  noteId: number,
  update: {
    title?: string
    content?: string
    project_id?: number | null
    is_pinned?: boolean
  },
): Promise<Note> {
  return request<Note>(`/notes/${noteId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function deleteNote(noteId: number): Promise<void> {
  return request<void>(`/notes/${noteId}`, {
    method: 'DELETE',
  })
}

export function getProjectDecisions(
  projectId: number,
): Promise<ProjectDecision[]> {
  return request<ProjectDecision[]>(
    `/projects/${projectId}/decisions`,
  )
}

export function createProjectDecision(
  projectId: number,
  payload: {
    title: string
    decision: string
    reason?: string | null
  },
): Promise<ProjectDecision> {
  return request<ProjectDecision>(
    `/projects/${projectId}/decisions`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export function deleteProjectDecision(
  projectId: number,
  decisionId: number,
): Promise<void> {
  return request<void>(
    `/projects/${projectId}/decisions/${decisionId}`,
    { method: 'DELETE' },
  )
}
