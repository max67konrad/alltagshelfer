export interface MorningBriefSettings {
  enabled: boolean
  brief_time: string
  timezone: string
  telegram_connected: boolean
  telegram_chat_id: number | null
  last_sent_at: string | null
  last_error: string | null
}

async function request<T>(path: string, method: string, body?: object): Promise<T> {
  const response = await fetch('/api/morning-brief' + path, {
    method, credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  if (!response.ok) {
    let message = 'HTTP ' + response.status
    try {
      const payload = await response.json()
      if (typeof payload.detail === 'string') message = payload.detail
    } catch { /* non-JSON response */ }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export const getMorningBriefSettings = () =>
  request<MorningBriefSettings>('/settings', 'GET')

export const updateMorningBriefSettings = (value: {
  enabled?: boolean
  brief_time?: string
  timezone?: string
}) => request<MorningBriefSettings>('/settings', 'PATCH', value)

export const createMorningBriefPairing = () =>
  request<{ code: string; expires_in_seconds: number; instruction: string }>('/pairing', 'POST')

export const disconnectMorningBrief = () =>
  request<MorningBriefSettings>('/link', 'DELETE')

export const previewMorningBrief = () =>
  request<{ content: string }>('/preview', 'POST')
