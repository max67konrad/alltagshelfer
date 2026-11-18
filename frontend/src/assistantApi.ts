import type {
  Idea,
  IdeaAIMode,
  IdeaAIOutput,
  IdeaSearchMatch,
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
      const data = await response.json()
      if (data.detail) {
        message = data.detail
      }
    } catch {
      // Ignore non-JSON error bodies.
    }

    throw new Error(message)
  }

  return response.json()
}

export function getIdeaAIOutputs(
  ideaId: number,
): Promise<IdeaAIOutput[]> {
  return request<IdeaAIOutput[]>(
    `/ideas/${ideaId}/ai`,
  )
}

export function runIdeaAIMode(
  ideaId: number,
  mode: IdeaAIMode,
  instruction?: string,
): Promise<IdeaAIOutput> {
  return request<IdeaAIOutput>(
    `/ideas/${ideaId}/ai/${mode}`,
    {
      method: 'POST',
      body: JSON.stringify({
        instruction:
          instruction?.trim() || null,
      }),
    },
  )
}

export function findSimilarIdeas(
  ideaId: number,
): Promise<IdeaSearchMatch[]> {
  return request<IdeaSearchMatch[]>(
    `/ideas/${ideaId}/similar`,
  )
}

export function searchIdeas(
  query: string,
  includeArchived = false,
): Promise<Idea[]> {
  const archived = includeArchived
    ? '&include_archived=true'
    : ''

  return request<Idea[]>(
    `/search/ideas?q=${encodeURIComponent(query)}${archived}`,
  )
}

export function aiSearchIdeas(
  query: string,
  includeArchived = false,
): Promise<IdeaSearchMatch[]> {
  return request<IdeaSearchMatch[]>(
    '/search/ideas/ai',
    {
      method: 'POST',
      body: JSON.stringify({
        query,
        include_archived: includeArchived,
      }),
    },
  )
}
