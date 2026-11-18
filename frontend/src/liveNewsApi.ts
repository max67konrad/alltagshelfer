/** v0.19 editorial headlines, never legacy NewsRun or generated claims. */
export type NewsTopic = 'deutschland' | 'welt' | 'wirtschaft' | 'it' | 'sicherheit' | 'ki'
export type NewsTopicFilter = NewsTopic | 'for_you' | 'all'
export type NewsSort = 'relevant' | 'latest'

export interface EditorialArticle {
  id: string
  title: string
  summary: string
  url: string
  source_id: string
  source: string
  section: string
  topics: NewsTopic[]
  published_at: string | null
  saved: boolean
  read: boolean
  score: number
}

export interface EditorialSource {
  id: string
  name: string
  publisher: string
  topic: NewsTopic
  status: string
}

export interface NewsSettings {
  topics: NewsTopic[]
  sources: string[]
  topic_options: { id: NewsTopic; label: string }[]
  source_options: EditorialSource[]
  provider: string
}

export interface NewsPageResult {
  items: EditorialArticle[]
  total: number
  updated_at: string
  stale: boolean
  sources: EditorialSource[]
  selected_topics: NewsTopic[]
  feed_type: 'editorial'
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch('/api/live-news' + path, {
    credentials: 'same-origin',
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (!response.ok) {
    let error = 'Nachrichten-Anfrage fehlgeschlagen (HTTP ' + response.status + ')'
    try {
      const data: { detail?: string } = await response.json()
      if (typeof data.detail === 'string') error = data.detail
    } catch { /* offline or non-JSON response */ }
    throw new Error(error)
  }
  return await response.json() as T
}

export function getEditorialNews(options: {
  topic?: NewsTopicFilter
  sort?: NewsSort
  source?: string
  unreadOnly?: boolean
  refresh?: boolean
} = {}): Promise<NewsPageResult> {
  const query = new URLSearchParams()
  if (options.topic) query.set('topic', options.topic)
  if (options.sort) query.set('sort', options.sort)
  if (options.source && options.source !== 'all') query.set('source', options.source)
  if (options.unreadOnly) query.set('unread_only', 'true')
  if (options.refresh) query.set('refresh', 'true')
  return request<NewsPageResult>('?' + query.toString())
}

export const getNewsHighlights = () => request<NewsPageResult>('/highlights')
export const getSavedNews = () => request<{ items: EditorialArticle[]; total: number }>('/saved')
export const getNewsSettings = () => request<NewsSettings>('/settings')
export const saveNewsSettings = (settings: { topics?: NewsTopic[]; sources?: string[] }) =>
  request<NewsSettings>('/settings', {
    method: 'PATCH', body: JSON.stringify(settings),
  })
export const updateNewsState = (articleId: string, data: { saved?: boolean; read?: boolean }) =>
  request<{ id: string; saved: boolean; read: boolean }>('/state/' + encodeURIComponent(articleId), {
    method: 'POST', body: JSON.stringify(data),
  })
