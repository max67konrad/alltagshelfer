import type {
  Reminder,
  ReminderRepeat,
  ReminderStatus,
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

export function getReminders(
  includeDone = false,
): Promise<Reminder[]> {
  return request<Reminder[]>(
    `/reminders?include_done=${includeDone}`,
  )
}

export function createReminder(
  payload: {
    title: string
    message?: string | null
    due_at: string
    repeat_rule?: ReminderRepeat | null
    task_id?: number | null
    project_id?: number | null
    idea_id?: number | null
  },
): Promise<Reminder> {
  return request<Reminder>('/reminders', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateReminder(
  reminderId: number,
  update: {
    title?: string
    message?: string | null
    due_at?: string
    repeat_rule?: ReminderRepeat | null
    status?: ReminderStatus
  },
): Promise<Reminder> {
  return request<Reminder>(`/reminders/${reminderId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function deleteReminder(
  reminderId: number,
): Promise<void> {
  return request<void>(`/reminders/${reminderId}`, {
    method: 'DELETE',
  })
}
