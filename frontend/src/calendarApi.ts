import type {
  CalendarDay,
  CalendarEvent,
  CalendarIntegration,
  CalendarPreference,
  CalendarSyncResult,
  DayPlan,
  ExternalCalendar,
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
      // Ignore non-JSON error bodies.
    }
    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export function getCalendarPreferences(): Promise<CalendarPreference> {
  return request<CalendarPreference>('/calendar/preferences')
}

export function updateCalendarPreferences(
  update: Partial<Pick<
    CalendarPreference,
    | 'timezone'
    | 'day_start'
    | 'day_end'
    | 'default_focus_minutes'
    | 'default_external_calendar_id'
  >>,
): Promise<CalendarPreference> {
  return request<CalendarPreference>('/calendar/preferences', {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function getCalendarIntegrations(): Promise<CalendarIntegration[]> {
  return request<CalendarIntegration[]>('/calendar/integrations')
}

export function connectICloudCalendar(payload: {
  username: string
  password: string
  label?: string
}): Promise<CalendarIntegration> {
  return request<CalendarIntegration>('/calendar/integrations/icloud', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateCalendarIntegration(
  integrationId: number,
  update: Partial<Pick<CalendarIntegration, 'label' | 'enabled' | 'sync_interval_minutes'>>,
): Promise<CalendarIntegration> {
  return request<CalendarIntegration>(`/calendar/integrations/${integrationId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function syncCalendarIntegration(integrationId: number): Promise<CalendarSyncResult> {
  return request<CalendarSyncResult>(`/calendar/integrations/${integrationId}/sync`, {
    method: 'POST',
  })
}

export function disconnectCalendarIntegration(integrationId: number): Promise<void> {
  return request<void>(`/calendar/integrations/${integrationId}`, {
    method: 'DELETE',
  })
}

export function getExternalCalendars(): Promise<ExternalCalendar[]> {
  return request<ExternalCalendar[]>('/calendar/external-calendars')
}

export function updateExternalCalendar(
  calendarId: number,
  update: Partial<Pick<ExternalCalendar, 'enabled' | 'is_default_target'>>,
): Promise<ExternalCalendar> {
  return request<ExternalCalendar>(`/calendar/external-calendars/${calendarId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function getCalendarEvents(
  start: string,
  end: string,
): Promise<CalendarEvent[]> {
  const params = new URLSearchParams({ start, end })
  return request<CalendarEvent[]>(`/calendar/events?${params.toString()}`)
}

export function createCalendarEvent(
  payload: {
    title: string
    description?: string | null
    start_at: string
    end_at: string
    all_day?: boolean
    location?: string | null
    project_id?: number | null
    task_id?: number | null
    external_calendar_id?: number | null
  },
): Promise<CalendarEvent> {
  return request<CalendarEvent>('/calendar/events', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateCalendarEvent(
  eventId: number,
  update: Partial<{
    title: string
    description: string | null
    start_at: string
    end_at: string
    all_day: boolean
    location: string | null
    project_id: number | null
    task_id: number | null
  }>,
): Promise<CalendarEvent> {
  return request<CalendarEvent>(`/calendar/events/${eventId}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
  })
}

export function deleteCalendarEvent(eventId: number): Promise<void> {
  return request<void>(`/calendar/events/${eventId}`, {
    method: 'DELETE',
  })
}

export function getCalendarDay(dateKey: string): Promise<CalendarDay> {
  return request<CalendarDay>(`/calendar/day/${dateKey}`)
}

export function createDayPlan(
  dateKey: string,
  instruction?: string,
): Promise<DayPlan> {
  return request<DayPlan>('/calendar/plan', {
    method: 'POST',
    body: JSON.stringify({
      date_key: dateKey,
      instruction: instruction?.trim() || null,
    }),
  })
}

export function applyDayPlan(planId: number): Promise<CalendarEvent[]> {
  return request<CalendarEvent[]>(`/calendar/plans/${planId}/apply`, {
    method: 'POST',
  })
}
