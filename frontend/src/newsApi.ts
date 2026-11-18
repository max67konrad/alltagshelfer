import type {
  DailyBriefV06,
  NewsBriefLength,
  NewsPreference,
  NewsRun,
  NewsTopic,
} from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: 'same-origin',
    ...init,
  })
  if (!response.ok) {
    let detail = `HTTP ${response.status}`
    try {
      const body = await response.json()
      if (body && typeof body.detail === 'string') detail = body.detail
    } catch {
      // keep HTTP fallback
    }
    throw new Error(detail)
  }
  return response.json()
}

export function getNewsPreferences(): Promise<NewsPreference> {
  return request('/api/news/preferences')
}

export function updateNewsPreferences(update: {
  topics?: NewsTopic[]
  custom_interests?: string | null
  brief_time?: string
  brief_length?: NewsBriefLength
  telegram_enabled?: boolean
  timezone?: string
}): Promise<NewsPreference> {
  return request('/api/news/preferences', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  })
}

export function getLatestNews(): Promise<NewsRun | null> {
  return request('/api/news/latest')
}

export function refreshNews(topics?: NewsTopic[]): Promise<NewsRun> {
  return request('/api/news/refresh', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topics: topics ?? null }),
  })
}

export function getLatestDailyBrief(): Promise<DailyBriefV06 | null> {
  return request('/api/news/brief/latest')
}

export function createDailyBrief(refreshNewsFirst = false): Promise<DailyBriefV06> {
  return request('/api/news/brief', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_news: refreshNewsFirst }),
  })
}
