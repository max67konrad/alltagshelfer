import type {
  CentralAssistantChatResponse,
  CentralAssistantMessage,
  AssistantConversation,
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
      // Ignore invalid JSON error bodies.
    }
    throw new Error(message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return response.json()
}

export function getAssistantMessages(): Promise<CentralAssistantMessage[]> {
  return request<CentralAssistantMessage[]>('/assistant/chat/messages')
}

export function sendAssistantMessage(
  content: string,
  projectId: number | null,
  conversationId?: number | null,
  newConversation = false,
): Promise<CentralAssistantChatResponse> {
  return request<CentralAssistantChatResponse>('/assistant/chat', {
    method: 'POST',
    body: JSON.stringify({
      content,
      project_id: projectId,
      conversation_id: conversationId ?? null,
      new_conversation: newConversation,
    }),
  })
}

export function clearAssistantMessages(): Promise<void> {
  return request<void>('/assistant/chat/messages', { method: 'DELETE' })
}

export function confirmAssistantAction(
  confirmationId: number,
): Promise<CentralAssistantMessage> {
  return request<CentralAssistantMessage>(`/assistant/chat/confirm/${confirmationId}`, {
    method: 'POST',
  })
}

export function cancelAssistantAction(
  confirmationId: number,
): Promise<CentralAssistantMessage> {
  return request<CentralAssistantMessage>(`/assistant/chat/cancel/${confirmationId}`, {
    method: 'POST',
  })
}

// Conversational threads are stored server-side, not in browser local storage.
export function getAssistantConversations(): Promise<AssistantConversation[]> {
  return request<AssistantConversation[]>('/assistant/chat/conversations')
}

export function getAssistantConversationMessages(id: number): Promise<CentralAssistantMessage[]> {
  return request<CentralAssistantMessage[]>(`/assistant/chat/conversations/${id}/messages`)
}

export function deleteAssistantConversation(id: number): Promise<void> {
  return request<void>(`/assistant/chat/conversations/${id}`, { method: 'DELETE' })
}

export function renameAssistantConversation(id: number, title: string): Promise<AssistantConversation> {
  return request<AssistantConversation>(`/assistant/chat/conversations/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({title}),
  })
}
