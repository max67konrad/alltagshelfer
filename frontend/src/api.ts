import type {
  Idea,
  IdeaChatResponse,
  IdeaMessage,
  User,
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
      const data = await response.json()

      if (data.detail) {
        message = data.detail
      }
    } catch {
      // Response war kein JSON.
    }

    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export function getIdeas(): Promise<Idea[]> {
  return request<Idea[]>('/ideas')
}

export function getIdea(id: number): Promise<Idea> {
  return request<Idea>(`/ideas/${id}`)
}

export function createIdea(originalText: string): Promise<Idea> {
  return request<Idea>('/ideas', {
    method: 'POST',
    body: JSON.stringify({
      original_text: originalText,
      source: 'web',
    }),
  })
}

export function analyzeIdea(id: number): Promise<Idea> {
  return request<Idea>(`/ideas/${id}/analyze`, {
    method: 'POST',
  })
}

export function deleteIdea(id: number): Promise<void> {
  return request<void>(`/ideas/${id}`, {
    method: 'DELETE',
  })
}

export function getMessages(id: number): Promise<IdeaMessage[]> {
  return request<IdeaMessage[]>(`/ideas/${id}/messages`)
}

export function sendIdeaMessage(
  id: number,
  content: string,
): Promise<IdeaChatResponse> {
  return request<IdeaChatResponse>(`/ideas/${id}/chat`, {
    method: 'POST',
    body: JSON.stringify({
      content,
    }),
  })
}

export function getCurrentUser(): Promise<User> {
  return request<User>('/auth/me')
}


export function login(
  username: string,
  password: string,
): Promise<User> {
  return request<User>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({
      username,
      password,
    }),
  })
}


export function logout(): Promise<void> {
  return request<void>('/auth/logout', {
    method: 'POST',
  })
}
