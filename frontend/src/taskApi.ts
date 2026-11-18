import type {
  GlobalTask,
  ProjectTaskPriority,
  ProjectTaskStatus,
} from './types'

const API_BASE = '/api'

export type TaskScope =
  | 'all'
  | 'open'
  | 'today'
  | 'overdue'
  | 'week'
  | 'doing'
  | 'done'
  | 'archived'
  | 'personal'
  | 'personal_all'

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(
    `${API_BASE}${path}`,
    {
      ...options,
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    },
  )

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

export function getTasks(
  scope: TaskScope = 'open',
): Promise<GlobalTask[]> {
  return request<GlobalTask[]>(
    `/tasks?scope=${encodeURIComponent(scope)}`,
  )
}

export function createGlobalTask(
  payload: {
    project_id?: number | null
    title: string
    description?: string | null
    priority?: ProjectTaskPriority
    due_date?: string | null
    milestone_id?: number | null
  },
): Promise<GlobalTask> {
  return request<GlobalTask>('/tasks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateGlobalTask(
  taskId: number,
  update: {
    title?: string
    description?: string | null
    status?: ProjectTaskStatus
    priority?: ProjectTaskPriority
    due_date?: string | null
    milestone_id?: number | null
  },
): Promise<GlobalTask> {
  return request<GlobalTask>(`/tasks/${taskId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function deleteGlobalTask(
  taskId: number,
): Promise<void> {
  return request<void>(`/tasks/${taskId}`, {
    method: 'DELETE',
  })
}
