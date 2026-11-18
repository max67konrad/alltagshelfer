import type {
  MemoryAskResponse,
  MemorySearchResult,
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

  return response.json()
}

export function searchMemory(
  query: string,
): Promise<MemorySearchResult[]> {
  return request<MemorySearchResult[]>(
    `/memory/search?query=${encodeURIComponent(query)}`,
  )
}

export function askMemory(
  query: string,
): Promise<MemoryAskResponse> {
  return request<MemoryAskResponse>('/memory/ask', {
    method: 'POST',
    body: JSON.stringify({ query }),
  })
}
