import type {
  ResearchMode,
  ResearchRun,
} from './types'

const API_BASE = '/api'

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
      if (body.detail) {
        message = body.detail
      }
    } catch {
      // Ignore non-JSON error bodies.
    }

    throw new Error(message)
  }

  return response.json()
}

export function getIdeaResearch(
  ideaId: number,
): Promise<ResearchRun[]> {
  return request<ResearchRun[]>(
    `/ideas/${ideaId}/research`,
  )
}

export function runIdeaResearch(
  ideaId: number,
  mode: ResearchMode,
  query?: string,
): Promise<ResearchRun> {
  return request<ResearchRun>(
    `/ideas/${ideaId}/research`,
    {
      method: 'POST',
      body: JSON.stringify({
        mode,
        query: query?.trim() || null,
      }),
    },
  )
}

export function getProjectResearch(
  projectId: number,
): Promise<ResearchRun[]> {
  return request<ResearchRun[]>(
    `/projects/${projectId}/research`,
  )
}

export function runProjectResearch(
  projectId: number,
  mode: ResearchMode,
  query?: string,
): Promise<ResearchRun> {
  return request<ResearchRun>(
    `/projects/${projectId}/research`,
    {
      method: 'POST',
      body: JSON.stringify({
        mode,
        query: query?.trim() || null,
      }),
    },
  )
}
